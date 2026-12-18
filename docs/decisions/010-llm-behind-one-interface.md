# 010. Language models behind one interface, with layered fallbacks and a sovereign option

**Status:** accepted (day 2)

## Context
The agents need reliable tool calling, structured output and image reading. A live operations centre cannot stop when a model API is slow, over quota or unreachable, and a Saudi government client may require that no data leaves the country.

## Decision
- One client (`centre/cognicity/llm.py`) for every call: structured output validated by Pydantic, timing and token counts recorded in the trace.
- Today: Gemini through Google's API. `gemini-4-hydrogen` for the incident agents, `gemini-3.5-flash` for the operator assistant and as the fallback, `gemini-embedding-2` for vectors.
- Failure handling, in order: back-off retry; **one repair turn** if the answer does not match the schema; the fallback model; a **circuit breaker**, so a dead model is skipped instead of retried on every call; then the rule-based templates (KB-05 §7.1). Degraded operation is shown on the console (§7.2).

## Sovereign deployment
The same interface takes an on-premises model server (OpenVINO Model Server or vLLM) on Xeon or Arc GPUs. Nothing else changes. Smaller local models make the code-enforced checks (005) more important, not less. Compare them with the evaluation in `experiments/` before switching.

## Why it was needed
On a quota-limited key the main model ran out after three incidents. The fallback worked, but each call first waited about 10 s on the dead model, which led to the circuit breaker.

## Evidence
`centre/tests/test_llm.py` (repair, fallback, breaker).
