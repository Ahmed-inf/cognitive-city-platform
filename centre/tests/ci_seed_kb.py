"""CI only: load the knowledge base into a throwaway database without the embedding API.

    uv run --package cognicity-centre python centre/tests/ci_seed_kb.py

The documents, clauses and BM25 terms are the real ones; the vectors are zeros, so dense search
means nothing in that database. It refuses to run against a database that already has a
knowledge base, so it cannot replace real vectors with zeros.
"""

import sys
from pathlib import Path

import psycopg

from cognicity import db, rag
from cognicity.config import get_settings


class ZeroEmbeddings:
    def embed(self, texts: list[str], _task: str) -> list[list[float]]:
        return [[0.0] * get_settings().embed_dim for _ in texts]


if __name__ == "__main__":
    url = get_settings().database_url
    db.migrate(url)
    with psycopg.connect(url) as conn:
        if conn.execute("SELECT EXISTS (SELECT 1 FROM kb_documents)").fetchone()[0]:
            sys.exit("this database already has a knowledge base; ci_seed_kb.py is for an empty CI database")
    rag.get_llm = ZeroEmbeddings  # what ingest calls for its embedder
    report = rag.ingest(Path(__file__).resolve().parents[2] / "knowledge_base")
    print(f"seeded {len(report['ingested'])} documents, {report['chunks']} clauses (zero vectors)")
