-- Knowledge base for RAG: one row per policy document, one per clause-level chunk.
-- Dense vectors (pgvector) and full-text (tsvector) live in the same row, so hybrid
-- search is two queries on one table. At ~150 chunks an exact scan is fast; add an
-- HNSW index (USING hnsw (embedding vector_cosine_ops)) when the corpus grows.
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE kb_documents (
    doc_id      TEXT PRIMARY KEY,          -- KB-03
    title       TEXT NOT NULL,
    version     TEXT,
    source_file TEXT NOT NULL,
    sha256      TEXT NOT NULL,             -- re-ingesting an unchanged file is a no-op
    ingested_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE kb_chunks (
    chunk_id     TEXT PRIMARY KEY,         -- "KB-03 §3.2": what the agents cite
    doc_id       TEXT NOT NULL REFERENCES kb_documents ON DELETE CASCADE,
    section      TEXT NOT NULL,            -- "3.2"
    heading_path TEXT NOT NULL,            -- "KB-03 Incident Severity ... > 3. Severity criteria > 3.2 High"
    text         TEXT NOT NULL,
    tsv          TSVECTOR GENERATED ALWAYS AS (to_tsvector('english', heading_path || ' ' || text)) STORED,
    embedding    VECTOR(768)               -- EMBED_DIM; changing it needs a new migration
);

CREATE INDEX kb_chunks_tsv ON kb_chunks USING GIN (tsv);
CREATE INDEX kb_chunks_doc ON kb_chunks (doc_id);
