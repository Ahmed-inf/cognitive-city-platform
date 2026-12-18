# 005. Policy retrieval at clause level, hybrid search chosen by measurement, rules enforced in code

**Status:** accepted (day 2; re-measured day 4 after merging the knowledge base into 5 documents)

## Context
Recommendations must cite the city's procedures ("Supporting sources: Traffic Incident Response Procedures, Emergency Escalation Guide"). A citation must point at the exact clause an operator can read, and a recommendation must not break a rule just because the model missed it.

## Decision
- **Chunk by clause**, not by token count: each numbered clause is one chunk with a stable id (`KB-02 §5.1`) and its heading path prepended, so "Purpose" under drone operations is not confused with "Purpose" under diversions. 200 clauses in 5 documents.
- **Hybrid retrieval in Postgres**: BM25 (in SQL) and gemini-embedding-2 vectors (pgvector), fused with weighted reciprocal rank fusion (dense ×2) together with a MiniLM cross-encoder re-ranker on OpenVINO.
- **Chosen by measurement**: 46 labelled questions, 12 configurations, paired bootstrap intervals. Equal-weight "hybrid" scored *below* dense alone. The shipped fusion ties with dense alone and keeps MRR 0.85 if the embedding API is down (plain full-text: 0.57).
- **Citations are checked**: a cited clause the retriever never returned for this incident is dropped and shown struck through.
- **Rules are enforced, not prompted**: minimum severity (KB-05 §5.1), mandatory responders, the Level 2 coordination cell at High (KB-02 §3.3), and what needs approval (KB-05 §4) are checked in code; a plan that misses one is repaired, and the repair is in the trace.

## Alternatives considered
| Option | Why not |
|---|---|
| Fixed-size chunks | Citations would point at fragments that cross clause boundaries |
| A separate vector database | One more system to run and secure for 200 clauses; pgvector keeps events, vectors and text search in one transaction |
| Trust the model to follow the procedures | A fallback model left out the Level 2 escalation in a live run; only a code check caught it |

## Evidence
`experiments/retrieval/RESULTS.md`; `centre/cognicity/rag.py`, `agents/policy.py`; tests `test_chunker.py`, `test_policy.py`, `test_sql.py`.
