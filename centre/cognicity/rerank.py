"""Cross-encoder reranker on OpenVINO (CPU in the centre; the same IR runs on an Intel GPU or NPU).

Why: the first stage (BM25 + vectors, fused with RRF) is fast because it scores the query and each
clause separately. A cross-encoder reads the query and a clause together, so it sees which words
answer which; it is too slow for the whole corpus but accurate on the top 20 candidates. This
two-stage "retrieve, then rerank" design is what Elastic, Vespa, Cohere and NVIDIA NeMo Retriever
ship (Nogueira & Cho 2019, "Passage Re-ranking with BERT").

Model: cross-encoder/ms-marco-MiniLM-L6-v2 (22M parameters, Apache-2.0), trained on MS MARCO
question-passage pairs; English, like the knowledge base and the retrieval queries. Pinned to a
revision with SHA-256 checks, converted once from ONNX to OpenVINO IR (FP16 weights).

Only stdlib, numpy, openvino and tokenizers at import time: the Docker build runs this file on its
own (`python rerank.py fetch DIR`) before the project code is copied, so the layer stays cached.

CLI:  python -m cognicity.rerank fetch [dir]
      python -m cognicity.rerank score "query" "passage" ["passage" ...]
"""

import argparse
import hashlib
import json
import logging
import math
import sys
import threading
import time
import urllib.request
from functools import lru_cache
from pathlib import Path

import numpy as np

log = logging.getLogger("centre.rerank")

REPO = "cross-encoder/ms-marco-MiniLM-L6-v2"
REVISION = "233902d25c440f23af6f7d6e94d2946bac0bee0a"
FILES = {  # path in the repo -> SHA-256 (the ONNX one equals the repo's LFS object id)
    "onnx/model.onnx": "5d3e70fd0c9ff14b9b5169a51e957b7a9c74897afd0a35ce4bd318150c1d4d4a",
    "tokenizer.json": "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66",
}
IR = "openvino_model.xml"
MAX_TOKENS = 384  # policy clauses are short; query + clause fits with room to spare


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def fetch(dest: Path) -> Path:
    """Download the pinned model files (verified), convert ONNX -> OpenVINO IR. Idempotent."""
    import openvino as ov

    src = dest / "src"
    src.mkdir(parents=True, exist_ok=True)
    for name, sha in FILES.items():
        local = src / Path(name).name
        if local.exists() and _sha256(local) == sha:
            continue
        url = f"https://huggingface.co/{REPO}/resolve/{REVISION}/{name}"
        log.info("downloading %s", url)
        tmp = local.with_suffix(local.suffix + ".part")
        urllib.request.urlretrieve(url, tmp)  # fixed https URL; checksum verified below
        if (got := _sha256(tmp)) != sha:
            tmp.unlink()
            raise RuntimeError(f"{name}: checksum {got} does not match the pinned {sha}")
        tmp.replace(local)
    model = ov.convert_model(str(src / "model.onnx"))
    ov.save_model(model, str(dest / IR), compress_to_fp16=True)
    (dest / "tokenizer.json").write_bytes((src / "tokenizer.json").read_bytes())
    info = {"repo": REPO, "revision": REVISION, "openvino": ov.get_version(), "max_tokens": MAX_TOKENS}
    (dest / "model_info.json").write_text(json.dumps(info, indent=2))
    log.info("reranker ready in %s", dest)
    return dest


class Reranker:
    """Scores (query, passage) pairs; higher is more relevant. Thread-safe."""

    def __init__(self, model_dir: Path, device: str = "CPU"):
        import openvino as ov
        from tokenizers import Tokenizer

        self.tok = Tokenizer.from_file(str(model_dir / "tokenizer.json"))
        self.tok.enable_truncation(max_length=MAX_TOKENS)  # pairs: the longer side is cut first
        self.tok.enable_padding(pad_id=self.tok.token_to_id("[PAD]") or 0, pad_token="[PAD]")
        core = ov.Core()
        model = core.read_model(str(model_dir / IR))
        self.inputs = {i.get_any_name() for i in model.inputs}
        t0 = time.perf_counter()
        self.compiled = core.compile_model(model, device, {"PERFORMANCE_HINT": "LATENCY"})
        self.device = device
        self._lock = threading.Lock()  # one infer request, shared by the runner threads
        log.info("reranker compiled for %s in %.0f ms", device, (time.perf_counter() - t0) * 1000)

    def score(self, query: str, passages: list[str], batch: int = 32) -> list[float]:
        """Relevance in (0, 1): the sigmoid of the model's logit, as sentence-transformers does."""
        out: list[float] = []
        for i in range(0, len(passages), batch):
            enc = self.tok.encode_batch([(query, p) for p in passages[i : i + batch]])
            feeds = {
                "input_ids": np.array([e.ids for e in enc], dtype=np.int64),
                "attention_mask": np.array([e.attention_mask for e in enc], dtype=np.int64),
            }
            if "token_type_ids" in self.inputs:
                feeds["token_type_ids"] = np.array([e.type_ids for e in enc], dtype=np.int64)
            with self._lock:
                logits = self.compiled(feeds)[0]
            out.extend(1.0 / (1.0 + math.exp(-float(x))) for x in np.asarray(logits).reshape(-1))
        return out


@lru_cache
def get_reranker() -> Reranker | None:
    """The configured reranker, or None if its files are missing (search then keeps the RRF order)."""
    from cognicity.config import get_settings

    s = get_settings()
    if not s.rerank_enabled:
        return None
    path = Path(s.rerank_dir)
    if not (path / IR).exists():
        log.warning("no reranker at %s (run: python -m cognicity.rerank fetch); keeping fused order", path)
        return None
    return Reranker(path, s.rerank_device)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    ap = argparse.ArgumentParser(prog="python -m cognicity.rerank")
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch", help="download (pinned, verified) and convert to OpenVINO IR")
    f.add_argument("dir", nargs="?", default="models/reranker")
    sc = sub.add_parser("score", help="score passages against a query")
    sc.add_argument("query")
    sc.add_argument("passages", nargs="+")
    sc.add_argument("--dir", default="models/reranker")
    args = ap.parse_args()
    if args.cmd == "fetch":
        fetch(Path(args.dir))
    else:
        r = Reranker(Path(args.dir))
        for p, s in sorted(
            zip(args.passages, r.score(args.query, args.passages), strict=True), key=lambda x: -x[1]
        ):
            print(f"{s:.4f}  {p[:100]}", file=sys.stdout)


if __name__ == "__main__":
    main()
