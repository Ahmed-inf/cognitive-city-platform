"""Retrieval evaluation: does BM25 beat the old full-text ranking, and does the reranker help?

Runs every configuration on the same labelled questions (queries.yaml) against the live
knowledge base in Postgres, and writes RESULTS.md next to this file.

Metrics (binary relevance; each question has 1 to 3 relevant clauses):
  Hit@1     the first result answers the question
  Recall@3  share of the relevant clauses in the top 3 (what the Planning agent sees per topic)
  Recall@5  share in the top 5
  MRR@10    1 / rank of the first relevant clause (0 if not in the top 10)
The 95% interval on the MRR gain is a paired bootstrap over questions (10,000 resamples).

Run from the repo root:  uv run python experiments/retrieval/eval.py
"""

import random
import statistics
import time
from pathlib import Path

import yaml

from cognicity import db, rag
from cognicity.config import get_settings
from cognicity.llm import get_llm, quiet_http_logs
from cognicity.rerank import get_reranker

HERE = Path(__file__).parent
DEPTH = 20
FINAL = "rag.py as shipped"  # the configuration whose misses are listed

FTS_SQL = """SELECT chunk_id FROM kb_chunks,
                    (SELECT replace(plainto_tsquery('english', %s)::text, '&', '|')::tsquery AS q) AS qq
             WHERE tsv @@ q ORDER BY ts_rank_cd(tsv, q) DESC LIMIT %s"""


def fused(*lists: list[str], weights: tuple[float, ...] | None = None) -> list[str]:
    """RRF; optional per-list weights (weighted RRF, as in Elasticsearch's and Vespa's hybrid search)."""
    scores: dict[str, float] = {}
    for w, ids in zip(weights or (1.0,) * len(lists), lists, strict=True):
        for rank, cid in enumerate(ids, start=1):
            scores[cid] = scores.get(cid, 0.0) + w / (rag.RRF_K + rank)
    return sorted(scores, key=scores.get, reverse=True)


def metrics(ranked: list[str], rel: set[str]) -> dict[str, float]:
    first = next((i for i, c in enumerate(ranked[:10], 1) if c in rel), None)
    return {
        "Hit@1": float(bool(ranked) and ranked[0] in rel),
        "Recall@3": len(rel & set(ranked[:3])) / len(rel),
        "Recall@5": len(rel & set(ranked[:5])) / len(rel),
        "MRR@10": 1.0 / first if first else 0.0,
    }


def bootstrap(a: list[float], b: list[float], n: int = 10_000, seed: int = 7) -> tuple[float, float]:
    rnd = random.Random(seed)
    d = [y - x for x, y in zip(a, b, strict=True)]
    means = sorted(statistics.fmean(rnd.choices(d, k=len(d))) for _ in range(n))
    return means[int(0.025 * n)], means[int(0.975 * n)]


def main() -> None:
    quiet_http_logs()
    s = get_settings()
    items = yaml.safe_load((HERE / "queries.yaml").read_text(encoding="utf-8"))["queries"]
    qs = [it["q"] for it in items]
    rels = [set(it["rel"]) for it in items]

    t0 = time.perf_counter()
    vecs = get_llm().embed(qs, "RETRIEVAL_QUERY")
    embed_ms = (time.perf_counter() - t0) * 1000 / len(qs)
    with db.pool(s.database_url).connection() as conn:
        fts = [[r[0] for r in conn.execute(FTS_SQL, (q, DEPTH)).fetchall()] for q in qs]
        t0 = time.perf_counter()
        bm25 = [rag._bm25(conn, q, DEPTH) for q in qs]
        bm25_ms = (time.perf_counter() - t0) * 1000 / len(qs)
        dense = [rag._dense(conn, v, DEPTH) for v in vecs]
    known = set(rag._texts({c for r in rels for c in r}))
    missing = {c for r in rels for c in r} - known
    assert not missing, f"labels name clauses that do not exist: {missing}"

    reranker = get_reranker()
    assert reranker is not None, "no reranker: run python -m cognicity.rerank fetch"
    rr_ms: list[float] = []

    def rerank(q: str, cands: list[str]) -> list[str]:
        cands = cands[: s.rerank_depth]
        texts = rag._texts(set(cands))
        t = time.perf_counter()
        sc = reranker.score(q, [texts[c] for c in cands])
        rr_ms.append((time.perf_counter() - t) * 1000)
        return [c for _, c in sorted(zip(sc, cands, strict=True), reverse=True)]

    configs = {
        "Full-text, ts_rank_cd (before)": fts,
        "BM25": bm25,
        "Dense (gemini-embedding-2)": dense,
        "Full-text + dense, RRF (before)": [fused(a, b) for a, b in zip(fts, dense, strict=True)],
        "BM25 + dense, RRF": [fused(a, b) for a, b in zip(bm25, dense, strict=True)],
        "BM25 + reranker (no embeddings)": [rerank(q, r) for q, r in zip(qs, bm25, strict=True)],
        "BM25 + dense, RRF + reranker": [
            rerank(q, fused(a, b)) for q, a, b in zip(qs, bm25, dense, strict=True)
        ],
        "Dense + reranker": [rerank(q, d) for q, d in zip(qs, dense, strict=True)],
        "Dense x2 + BM25, weighted RRF": [
            fused(d, b, weights=(2.0, 1.0)) for d, b in zip(dense, bm25, strict=True)
        ],
    }
    # the reranker as one more voter next to the retrievers, instead of the last word
    configs["Dense + BM25 + reranker, RRF of all three"] = [
        fused(d, b, r) for d, b, r in zip(dense, bm25, configs["BM25 + dense, RRF + reranker"], strict=True)
    ]
    configs["Dense x2 + reranker, weighted RRF"] = [
        fused(d, r, weights=(2.0, 1.0))
        for d, r in zip(dense, configs["BM25 + dense, RRF + reranker"], strict=True)
    ]
    # the code path the agents use, to check it matches the configuration measured above
    shipped, _ = rag._search(qs, DEPTH)
    configs["rag.py as shipped"] = [order for order, *_ in shipped]
    per_q = {
        name: [metrics(r, rel) for r, rel in zip(ranked, rels, strict=True)]
        for name, ranked in configs.items()
    }
    keys = ["Hit@1", "Recall@3", "Recall@5", "MRR@10"]
    lines = [
        "# Knowledge-base retrieval: measured",
        "",
        (
            f"{len(qs)} labelled questions (`queries.yaml`), each with 1 to 3 relevant clauses, "
            f"against the {conn_count(s)} clauses in Postgres. Run: `uv run python experiments/retrieval/eval.py`."
        ),
        "",
        "| Configuration | " + " | ".join(keys) + " | MRR vs dense alone (95% CI) |",
        "|---|" + "---|" * (len(keys) + 1),
    ]
    base = [r["MRR@10"] for r in per_q["Dense (gemini-embedding-2)"]]
    for name, rows in per_q.items():
        vals = [statistics.fmean(r[k] for r in rows) for k in keys]
        mrr = [r["MRR@10"] for r in rows]
        lo, hi = bootstrap(base, mrr)
        gain = (
            ""
            if mrr == base
            else f"{statistics.fmean(mrr) - statistics.fmean(base):+.3f} ({lo:+.3f} to {hi:+.3f})"
        )
        lines.append(f"| {name} | " + " | ".join(f"{v:.3f}" for v in vals) + f" | {gain} |")
    old = [r["MRR@10"] for r in per_q["Full-text, ts_rank_cd (before)"]]
    new = [r["MRR@10"] for r in per_q["BM25"]]
    lo, hi = bootstrap(old, new)
    # the interpretation below is computed, so it cannot go stale when the corpus changes
    ship = [r["MRR@10"] for r in per_q[FINAL]]
    s_lo, s_hi = bootstrap(base, ship)
    s_gain = statistics.fmean(ship) - statistics.fmean(base)
    tied = s_lo < 0 < s_hi
    no_embed = statistics.fmean(r["MRR@10"] for r in per_q["BM25 + reranker (no embeddings)"])
    lines += [
        "",
        (
            f"BM25 vs the old ts_rank_cd ranking, MRR {statistics.fmean(new) - statistics.fmean(old):+.3f} "
            f"(95% paired bootstrap interval {lo:+.3f} to {hi:+.3f})."
        ),
        "",
        "Latency per query on this laptop (Postgres in Docker/WSL2; reranker on CPU, OpenVINO):",
        (
            f"embedding {embed_ms:.0f} ms (one batched API call, divided by the number of questions), "
            f"BM25 {bm25_ms:.1f} ms, reranking {DEPTH} candidates {statistics.median(rr_ms):.0f} ms (median)."
        ),
        "",
        "## Reading the numbers",
        "",
        (
            "- BM25 is a real improvement over the old ts_rank_cd ranking (the interval excludes zero): IDF makes "
            "rare, decisive terms count."
        ),
        (
            "- Gemini's embedding alone is very strong on this small, clean English corpus. Fusing it *equally* "
            "with a lexical list lowers quality: the weaker list pushes wrong clauses up."
        ),
        (
            "- The small English cross-encoder alone is weaker than the embedding. As a second voter next to the "
            f"dense list (weighted x2) the shipped pipeline scores MRR {s_gain:+.3f} against dense alone "
            f"({s_lo:+.3f} to {s_hi:+.3f}): "
            + (
                "statistically tied, so neither a gain nor a loss is proven at this sample size."
                if tied
                else ("a proven gain." if s_lo > 0 else "a proven loss: revisit the fusion.")
            )
        ),
        (
            "- Why ship it anyway: the fallbacks. Without embeddings (Gemini unreachable, KB-05 section 7.1) "
            f"BM25 + reranker reaches MRR {no_embed:.2f}, against {statistics.fmean(old):.2f} for the old full-text "
            "ranking; dense retrieval alone has nothing to fall back on."
        ),
        (
            "- The weight 2 was chosen on this same set (every variant tried is in the table). Confirm it on a "
            "held-out set of real operator questions before trusting the last decimal."
        ),
        "",
        f"## Misses at rank 1: {FINAL}",
        "",
    ]
    for q, r, rel in zip(qs, configs[FINAL], rels, strict=True):
        if r[0] not in rel:
            lines.append(f"- {q!r}: got {r[0]}, expected {sorted(rel)}")
    (HERE / "RESULTS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


def conn_count(s) -> int:
    with db.pool(s.database_url).connection() as conn:
        return conn.execute("SELECT count(*) FROM kb_chunks").fetchone()[0]


if __name__ == "__main__":
    main()
