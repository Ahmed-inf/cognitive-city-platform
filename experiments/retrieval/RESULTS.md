# Knowledge-base retrieval: measured

46 labelled questions (`queries.yaml`), each with 1 to 3 relevant clauses, against the 200 clauses in Postgres. Run: `uv run python experiments/retrieval/eval.py`.

| Configuration | Hit@1 | Recall@3 | Recall@5 | MRR@10 | MRR vs dense alone (95% CI) |
|---|---|---|---|---|---|
| Full-text, ts_rank_cd (before) | 0.435 | 0.558 | 0.645 | 0.575 | -0.386 (-0.504 to -0.272) |
| BM25 | 0.609 | 0.699 | 0.743 | 0.706 | -0.255 (-0.371 to -0.142) |
| Dense (gemini-embedding-2) | 0.935 | 0.953 | 0.993 | 0.961 |  |
| Full-text + dense, RRF (before) | 0.696 | 0.764 | 0.957 | 0.808 | -0.153 (-0.235 to -0.077) |
| BM25 + dense, RRF | 0.739 | 0.786 | 0.946 | 0.830 | -0.131 (-0.210 to -0.057) |
| BM25 + reranker (no embeddings) | 0.804 | 0.812 | 0.830 | 0.851 | -0.109 (-0.211 to -0.016) |
| BM25 + dense, RRF + reranker | 0.826 | 0.855 | 0.880 | 0.890 | -0.070 (-0.158 to +0.009) |
| Dense + reranker | 0.826 | 0.855 | 0.913 | 0.888 | -0.073 (-0.160 to +0.006) |
| Dense x2 + BM25, weighted RRF | 0.826 | 0.880 | 0.964 | 0.885 | -0.076 (-0.144 to -0.019) |
| Dense + BM25 + reranker, RRF of all three | 0.848 | 0.841 | 0.935 | 0.895 | -0.066 (-0.143 to +0.007) |
| Dense x2 + reranker, weighted RRF | 0.913 | 0.935 | 0.975 | 0.947 | -0.013 (-0.067 to +0.035) |
| rag.py as shipped | 0.913 | 0.935 | 0.975 | 0.947 | -0.013 (-0.067 to +0.035) |

BM25 vs the old ts_rank_cd ranking, MRR +0.131 (95% paired bootstrap interval +0.060 to +0.213).

Latency per query on this laptop (Postgres in Docker/WSL2; reranker on CPU, OpenVINO):
embedding 29 ms (one batched API call, divided by the number of questions), BM25 0.5 ms, reranking 20 candidates 66 ms (median).

## Reading the numbers

- BM25 is a real improvement over the old ts_rank_cd ranking (the interval excludes zero): IDF makes rare, decisive terms count.
- Gemini's embedding alone is very strong on this small, clean English corpus. Fusing it *equally* with a lexical list lowers quality: the weaker list pushes wrong clauses up.
- The small English cross-encoder alone is weaker than the embedding. As a second voter next to the dense list (weighted x2) the shipped pipeline scores MRR -0.013 against dense alone (-0.067 to +0.035): statistically tied, so neither a gain nor a loss is proven at this sample size.
- Why ship it anyway: the fallbacks. Without embeddings (Gemini unreachable, KB-05 section 7.1) BM25 + reranker reaches MRR 0.85, against 0.57 for the old full-text ranking; dense retrieval alone has nothing to fall back on.
- The weight 2 was chosen on this same set (every variant tried is in the table). Confirm it on a held-out set of real operator questions before trusting the last decimal.

## Misses at rank 1: rag.py as shipped

- 'a car is burning on the highway': got KB-01 §3.5, expected ['KB-01 §4.4']
- 'someone was hit by a car while crossing the street': got KB-02 §10.2, expected ['KB-01 §4.5']
- 'the drone sees normal traffic at the reported location': got KB-01 §3.4, expected ['KB-03 §13.3']
- 'maximum length of a road sign message': got KB-04 §6.2, expected ['KB-04 §6.1']
