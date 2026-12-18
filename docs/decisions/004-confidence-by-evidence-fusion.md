# 004. Confidence is computed from the evidence, not asked of the model

**Status:** accepted (day 2)

## Context
The brief's example output shows "Confidence: 92%". Operators act on that number, and the city's own policy (KB-02 §12.1) says confidence must come from calibrated evidence fusion, not from a model's self-report. Language models' stated confidence is poorly calibrated and changes between runs.

## Decision
Log-odds evidence fusion. Start from a prior per incident type; each piece of evidence adds its source's reliability (documented per source type in KB-02 §12) times its relation to the hypothesis (direct, consistent, contradicting); convert back to a probability. Evidence the investigation looked up with tools counts only if the tool result really contains it.

Bands follow KB-02 §12.2: High ≥ 85%, Medium 60–84%, Low < 60%. Severity is never lowered because confidence is low (§12.3): a Low-confidence High-severity incident is handled as High, with verification requested.

## Alternatives considered
| Option | Why not |
|---|---|
| Ask the model for a percentage | Uncalibrated, not reproducible, not explainable |
| A trained classifier | Needs labelled incident history the city does not have yet; the fusion's reliabilities can be fitted from that history later |
| Bayesian network | More expressive, but harder to explain to an operator; log-odds addition is the naive-Bayes special case and shows each contribution |

## Consequences
- Every report lists each source's contribution (for example drone direct +3.58, sensor consistent +0.97), so the number can be checked.
- Measured behaviour: the brief's example scores 91–92% before the drone and 100% after it; a single unconfirmed citizen report scores 24% (Low) and requests verification.

## Evidence
`centre/cognicity/agents/confidence.py`, tests in `centre/tests/test_graph.py`; evidence reports in `docs/evidence/`.
