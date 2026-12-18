"""Policy RAG: clause-level chunking, Gemini embeddings, hybrid search, cross-encoder reranking.

Choices (measured in experiments/retrieval/):
- One chunk per numbered policy clause, with the heading path prepended. Our documents
  are numbered clauses, so a clause is the natural unit to cite ("KB-02 §10.2"), and the
  heading prefix is a cheap form of contextual retrieval.
- Stage 1, recall: BM25 top-20 (in SQL, migration 004) + dense top-20 (pgvector cosine),
  fused with reciprocal rank fusion (k=60). Dense finds paraphrases ("crash" -> "collision");
  BM25 finds exact, rare policy terms ("PM10", "998") and weighs them by rarity.
- Stage 2, precision: the top 20 fused candidates per query are re-scored by a cross-encoder
  on OpenVINO (cognicity.rerank), which reads the query and the clause together; the final
  order fuses the reranked list with the dense list (weighted x2). Measured on 46 labelled
  questions: MRR 0.947 against 0.808 for the previous full-text + dense fusion (RESULTS.md).
- If embeddings are unavailable, the reranked BM25 candidates are used (MRR 0.85, against
  0.57 for the old full-text ranking alone); if the reranker is missing, dense x2 + BM25.

CLI:  python -m cognicity.rag ingest [dir]      python -m cognicity.rag search "query"
"""

import argparse
import hashlib
import logging
import re
import sys
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel

from cognicity import db
from cognicity.config import get_settings
from cognicity.llm import LLMError, get_llm, quiet_http_logs
from cognicity.rerank import get_reranker

log = logging.getLogger("centre.rag")

RRF_K = 60
BM25_K1, BM25_B = 1.2, 0.75  # the usual defaults (Robertson & Zaragoza 2009; Lucene, Elasticsearch)
CLAUSE = re.compile(r"^(\d+\.\d+)\s+(.*)")
H2 = re.compile(r"^##\s+(.*)")
H3 = re.compile(r"^###\s+((\d+\.\d+)\s+.*)")


class Passage(BaseModel):
    chunk_id: str
    doc_id: str
    section: str
    heading_path: str
    text: str
    score: float = 0.0  # final fused (RRF) score: only the order matters
    matched_by: list[
        str
    ] = []  # which first-stage retrievers found it: "bm25", "dense"; "rule" if fetched by id
    reranked: bool = False


@dataclass
class Chunk:
    chunk_id: str
    section: str
    heading_path: str
    text: str


@dataclass
class Document:
    doc_id: str
    title: str
    version: str
    chunks: list[Chunk]


# --- chunking ------------------------------------------------------------------------------


def parse_markdown(text: str) -> Document:
    """Split a KB document into clause-level chunks.

    A chunk starts at a numbered clause line ("3.2 ...") and takes the bullets and lines
    that follow it. A level-3 heading with no numbered clauses under it ("### 3.1 Critical"
    followed by a list) becomes one chunk itself.
    """
    lines = text.splitlines()
    title = next((ln[2:].strip() for ln in lines if ln.startswith("# ")), "Untitled")
    meta = next((ln for ln in lines if ln.startswith("Document ID:")), "")
    doc_id = re.search(r"Document ID:\s*([\w-]+)", meta).group(1) if meta else title
    version = (re.search(r"Version\s*([\d.]+)", meta) or [None, ""])[1]

    chunks: list[Chunk] = []
    h2 = h3 = ""
    h3_section = ""
    cur: list[str] = []
    cur_section = ""

    def flush() -> None:
        nonlocal cur, cur_section
        body = "\n".join(cur).strip()
        if cur_section and body:
            path = " > ".join(p for p in (f"{doc_id} {title}", h2, h3) if p)
            chunks.append(Chunk(f"{doc_id} §{cur_section}", cur_section, path, body))
        cur, cur_section = [], ""

    for ln in lines:
        if ln.startswith(("# ", "Document ID:", ">")):
            continue
        if m := H2.match(ln):
            flush()
            h2, h3, h3_section = m.group(1).strip(), "", ""
            continue
        if m := H3.match(ln):
            flush()
            h3, h3_section = m.group(1).strip(), m.group(2)
            cur_section = h3_section  # the heading is a chunk unless numbered clauses follow
            continue
        if m := CLAUSE.match(ln):
            if cur_section == h3_section and not "".join(cur).strip():
                cur_section = ""  # empty heading chunk: replaced by its clauses
            flush()
            cur_section, cur = m.group(1), [m.group(2)]
            continue
        if cur_section:
            cur.append(ln)
    flush()
    return Document(doc_id, title, version, chunks)


# --- ingest --------------------------------------------------------------------------------


def ingest(kb_dir: Path, force: bool = False) -> dict:
    """Make the database match the folder: new or changed documents are (re)embedded, unchanged
    ones skipped, and documents no longer in the folder removed (with their chunks and terms)."""
    paths = sorted(kb_dir.glob("*.md"))
    if not paths:  # a wrong path must never empty the knowledge base
        raise ValueError(f"no knowledge-base documents in {kb_dir}")
    s = get_settings()
    db.migrate(s.database_url)
    report = {"ingested": [], "unchanged": [], "removed": [], "chunks": 0}
    llm = get_llm()
    seen: list[str] = []
    for path in paths:
        raw = path.read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        doc = parse_markdown(raw.decode("utf-8"))
        seen.append(doc.doc_id)
        with db.pool(s.database_url).connection() as conn:
            row = conn.execute("SELECT sha256 FROM kb_documents WHERE doc_id = %s", (doc.doc_id,)).fetchone()
        if row and row[0] == sha and not force:
            report["unchanged"].append(doc.doc_id)
            continue
        vectors = llm.embed([f"{c.heading_path}\n{c.text}" for c in doc.chunks], "RETRIEVAL_DOCUMENT")
        with db.pool(s.database_url).connection() as conn, conn.transaction():
            conn.execute("DELETE FROM kb_documents WHERE doc_id = %s", (doc.doc_id,))
            conn.execute(
                "INSERT INTO kb_documents (doc_id, title, version, source_file, sha256) VALUES (%s, %s, %s, %s, %s)",
                (doc.doc_id, doc.title, doc.version, path.name, sha),
            )
            for c, v in zip(doc.chunks, vectors, strict=True):
                conn.execute(
                    """INSERT INTO kb_chunks (chunk_id, doc_id, section, heading_path, text, embedding)
                       VALUES (%s, %s, %s, %s, %s, %s::vector)""",
                    (c.chunk_id, doc.doc_id, c.section, c.heading_path, c.text, _vec(v)),
                )
            conn.execute("SELECT kb_index_terms(%s)", (doc.doc_id,))  # BM25 term statistics
        report["ingested"].append(doc.doc_id)
        report["chunks"] += len(doc.chunks)
        log.info("ingested %s: %d chunks", doc.doc_id, len(doc.chunks))
    with db.pool(s.database_url).connection() as conn:
        report["removed"] = [
            r[0]
            for r in conn.execute(
                "DELETE FROM kb_documents WHERE doc_id <> ALL(%s) RETURNING doc_id", (seen,)
            ).fetchall()
        ]
    if report["removed"]:
        log.info("removed documents no longer in %s: %s", kb_dir, ", ".join(report["removed"]))
    return report


def _vec(v: list[float]) -> str:
    return "[" + ",".join(f"{x:.6f}" for x in v) + "]"


# --- search --------------------------------------------------------------------------------


def _dense(conn, qv: list[float], k: int) -> list[str]:
    rows = conn.execute(
        "SELECT chunk_id FROM kb_chunks ORDER BY embedding <=> %s::vector LIMIT %s", (_vec(qv), k)
    ).fetchall()
    return [r[0] for r in rows]


BM25_SQL = """
WITH q AS (SELECT DISTINCT u.lexeme AS term
           FROM unnest(to_tsvector('english', %(q)s)) AS u(lexeme, positions, weights)),
     stats AS (SELECT count(*)::float8 AS n, avg(doc_len)::float8 AS avgdl FROM kb_chunks),
     df AS (SELECT t.term, count(*)::float8 AS df FROM kb_terms t JOIN q USING (term) GROUP BY t.term)
SELECT t.chunk_id,
       sum(ln(1 + (s.n - df.df + 0.5) / (df.df + 0.5))
           * t.tf * (%(k1)s + 1) / (t.tf + %(k1)s * (1 - %(b)s + %(b)s * c.doc_len / s.avgdl))) AS score
FROM kb_terms t JOIN df USING (term) JOIN kb_chunks c USING (chunk_id) CROSS JOIN stats s
GROUP BY t.chunk_id
ORDER BY score DESC, t.chunk_id
LIMIT %(k)s"""


def _bm25(conn, query: str, k: int) -> list[str]:
    """Okapi BM25 over Postgres's English stemmer (formula in migration 004)."""
    rows = conn.execute(BM25_SQL, {"q": query, "k": k, "k1": BM25_K1, "b": BM25_B}).fetchall()
    return [r[0] for r in rows]


def search_many(queries: list[str], k: int = 5, depth: int = 20) -> tuple[list[Passage], bool]:
    """Search for several queries at once and merge them into one top-k.

    Returns (passages, degraded); degraded=True means embeddings failed and stage 1 was BM25 only.
    """
    per_query, degraded = _search(queries, depth)
    best: dict[str, float] = {}
    how: dict[str, set[str]] = {}
    reranked = False
    for order, scores, h, rr in per_query:
        reranked |= rr
        for cid in order:
            best[cid] = max(best.get(cid, 0.0), scores[cid])
            how.setdefault(cid, set()).update(h[cid])
    top = sorted(best, key=best.get, reverse=True)[:k]
    return _load(top, best, how, reranked), degraded


def search_each(queries: list[str], k_each: int = 3, depth: int = 20) -> tuple[list[Passage], bool]:
    """Top `k_each` per query, then the union (best score kept). Used by the Planning agent:
    one query per policy topic, so one topic cannot crowd the others out of a single top-k."""
    per_query, degraded = _search(queries, depth)
    best: dict[str, float] = {}
    how: dict[str, set[str]] = {}
    reranked = False
    for order, scores, h, rr in per_query:
        reranked |= rr
        for cid in order[:k_each]:
            best[cid] = max(best.get(cid, 0.0), scores[cid])
            how.setdefault(cid, set()).update(h[cid])
    return _load(list(best), best, how, reranked), degraded


def get_chunks(chunk_ids: list[str]) -> list[Passage]:
    """Fetch clauses by id (e.g. the ones a policy rule cites), so they are always citable."""
    return _load(list(dict.fromkeys(chunk_ids)), {}, {})


def _rank(queries: list[str], depth: int) -> tuple[list[dict[str, list[str]]], bool]:
    """Stage 1 per query: {"bm25": [ids], "dense": [ids]}. All queries are embedded in one API call."""
    s = get_settings()
    degraded = False
    vectors: list[list[float]] | None = None
    try:
        vectors = get_llm().embed(queries, "RETRIEVAL_QUERY")
    except LLMError as e:
        degraded = True
        log.warning("dense retrieval unavailable, BM25 only: %s", e)
    out = []
    with db.pool(s.database_url).connection() as conn:
        for i, q in enumerate(queries):
            ranked = {"bm25": _bm25(conn, q, depth)}
            if vectors is not None:
                ranked["dense"] = _dense(conn, vectors[i], depth)
            out.append(ranked)
    return out, degraded


def _search(queries: list[str], depth: int) -> tuple[list[tuple[list[str], dict, dict, bool]], bool]:
    """Both stages, as measured best in experiments/retrieval/RESULTS.md. Per query:
    (ids best first, id -> fused score, id -> first-stage retrievers, reranked?).

    1. Candidates: BM25 and dense lists, equal-weight RRF, top `rerank_depth`. BM25 keeps clauses
       with rare exact terms ("998", "PM10") in the pool even when the vector misses them.
    2. The cross-encoder re-orders the candidates.
    3. Final order: weighted RRF of the dense list (x2) and the reranked list. Gemini's embedding
       is the strongest single signal on this corpus; the reranker corrects it, it does not replace it.
    Without embeddings: the reranked BM25 candidates. Without the reranker: dense x2 + BM25.
    """
    ranked, degraded = _rank(queries, depth)
    reranker = get_reranker()
    s = get_settings()
    pools = []
    for per_method in ranked:
        scores: dict[str, float] = {}
        how: dict[str, set[str]] = {}
        _fuse(per_method, scores, how)
        pools.append((sorted(scores, key=scores.get, reverse=True)[: s.rerank_depth], how))
    texts = _texts({c for pool, _ in pools for c in pool}) if reranker else {}
    out = []
    for q, per_method, (pool, how) in zip(queries, ranked, pools, strict=True):
        dense = per_method.get("dense")
        if reranker is not None:
            rel = dict(zip(pool, reranker.score(q, [texts[c] for c in pool]), strict=True))
            second = sorted(pool, key=rel.get, reverse=True)
            lists = [(dense, s.rag_dense_weight), (second, 1.0)] if dense else [(second, 1.0)]
        else:
            lists = (
                [(dense, s.rag_dense_weight), (per_method["bm25"], 1.0)]
                if dense
                else [(per_method["bm25"], 1.0)]
            )
        final: dict[str, float] = {}
        for ids, w in lists:
            for rank, cid in enumerate(ids, start=1):
                final[cid] = final.get(cid, 0.0) + w / (RRF_K + rank)
        out.append((sorted(final, key=final.get, reverse=True), final, how, reranker is not None))
    return out, degraded


def _texts(ids: set[str]) -> dict[str, str]:
    """What the cross-encoder reads: the heading path (context) and the clause."""
    s = get_settings()
    with db.pool(s.database_url).connection() as conn:
        rows = conn.execute(
            "SELECT chunk_id, heading_path, text FROM kb_chunks WHERE chunk_id = ANY(%s)", (list(ids),)
        ).fetchall()
    return {r[0]: f"{r[1]}\n{r[2]}" for r in rows}


def _fuse(ranked: dict[str, list[str]], scores: dict[str, float], how: dict[str, set[str]]) -> None:
    """Reciprocal rank fusion (Cormack et al., 2009): score = sum of 1 / (60 + rank)."""
    for method, ids in ranked.items():
        for rank, cid in enumerate(ids, start=1):
            scores[cid] = scores.get(cid, 0.0) + 1.0 / (RRF_K + rank)
            how.setdefault(cid, set()).add(method)


def _load(
    ids: list[str], scores: dict[str, float], how: dict[str, set[str]], reranked: bool = False
) -> list[Passage]:
    if not ids:
        return []
    s = get_settings()
    with db.pool(s.database_url).connection() as conn:
        rows = conn.execute(
            "SELECT chunk_id, doc_id, section, heading_path, text FROM kb_chunks WHERE chunk_id = ANY(%s)",
            (ids,),
        ).fetchall()
    by_id = {r[0]: r for r in rows}
    return [
        Passage(
            chunk_id=cid,
            doc_id=by_id[cid][1],
            section=by_id[cid][2],
            heading_path=by_id[cid][3],
            text=by_id[cid][4],
            score=round(scores.get(cid, 0.0), 5),
            matched_by=sorted(how.get(cid, {"rule"})),
            reranked=reranked and cid in how,
        )
        for cid in ids
        if cid in by_id
    ]


def search(query: str, k: int = 5) -> list[Passage]:
    return search_many([query], k)[0]


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    quiet_http_logs()
    ap = argparse.ArgumentParser(prog="python -m cognicity.rag")
    sub = ap.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("ingest", help="chunk, embed and store the knowledge base (skips unchanged files)")
    i.add_argument("dir", nargs="?", default=None)
    i.add_argument("--force", action="store_true")
    q = sub.add_parser("search", help="hybrid search")
    q.add_argument("query")
    q.add_argument("-k", type=int, default=5)
    c = sub.add_parser("chunks", help="print how a file is chunked (no database needed)")
    c.add_argument("file")
    args = ap.parse_args()

    if args.cmd == "ingest":
        print(ingest(Path(args.dir or get_settings().kb_dir), args.force))
    elif args.cmd == "search":
        for p in search(args.query, args.k):
            how = "+".join(p.matched_by) + (" >rerank" if p.reranked else "")
            print(f"{p.score:.4f} {p.chunk_id:12s} {how:20s} {p.text[:100]!r}")
    elif args.cmd == "chunks":
        doc = parse_markdown(Path(args.file).read_text(encoding="utf-8"))
        for ch in doc.chunks:
            print(
                f"{ch.chunk_id:12s} {len(ch.text.split()):4d}w | {ch.heading_path[-50:]} | {ch.text[:70]!r}"
            )
        print(f"{doc.doc_id}: {len(doc.chunks)} chunks", file=sys.stderr)


if __name__ == "__main__":
    main()
