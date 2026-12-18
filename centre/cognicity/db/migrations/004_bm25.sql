-- Okapi BM25 for the knowledge base, in plain SQL on any Postgres (managed ones included; no
-- extension). Terms come from the tsvector already stored per chunk, so BM25 uses Postgres's own
-- English parser, stop words and Snowball stemmer: "collisions" and "collision" are one term.
--
--   score(q, d) = Σ_t∈q  idf(t) · tf(t,d)·(k1+1) / (tf(t,d) + k1·(1 − b + b·|d|/avgdl))
--   idf(t)      = ln(1 + (N − df(t) + 0.5) / (df(t) + 0.5))          (Lucene's form, never negative)
--
-- Robertson & Zaragoza (2009), "The Probabilistic Relevance Framework: BM25 and Beyond".
-- ts_rank_cd, used before, scores term proximity and has no IDF: a word that appears in every
-- clause ("incident") weighed as much as a rare, decisive one ("PM10", "998").

CREATE TABLE kb_terms (
    term     TEXT NOT NULL,                -- stemmed lexeme, e.g. 'collis'
    chunk_id TEXT NOT NULL REFERENCES kb_chunks ON DELETE CASCADE,
    tf       INT  NOT NULL,                -- occurrences of the term in the chunk
    PRIMARY KEY (term, chunk_id)           -- lookups go term -> chunks
);
CREATE INDEX kb_terms_chunk ON kb_terms (chunk_id);

ALTER TABLE kb_chunks ADD COLUMN doc_len INT NOT NULL DEFAULT 0;  -- |d|: terms in the chunk after stop words

-- (Re)build the term table for one document; called by ingest in the same transaction as the insert.
CREATE FUNCTION kb_index_terms(p_doc TEXT) RETURNS void LANGUAGE sql AS $$
    DELETE FROM kb_terms WHERE chunk_id IN (SELECT chunk_id FROM kb_chunks WHERE doc_id = p_doc);
    INSERT INTO kb_terms (term, chunk_id, tf)
        SELECT u.lexeme, c.chunk_id, coalesce(array_length(u.positions, 1), 1)
        FROM kb_chunks c, unnest(c.tsv) AS u(lexeme, positions, weights)
        WHERE c.doc_id = p_doc;
    UPDATE kb_chunks c
        SET doc_len = coalesce((SELECT sum(t.tf) FROM kb_terms t WHERE t.chunk_id = c.chunk_id), 0)
        WHERE c.doc_id = p_doc;
$$;

-- documents ingested before this migration
SELECT kb_index_terms(doc_id) FROM kb_documents;
