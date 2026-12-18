# Decision records

Why the platform is built the way it is. One file per decision: the context, what was decided, what else was considered and why not, the consequences, and where the evidence is. Numbers are measured on the development machine; the evidence folders are `docs/evidence/`, `experiments/` and the tests.

| # | Decision | In one line |
|---|---|---|
| [001](001-edge-inference-on-the-npu.md) | Detection at the edge, on the Intel NPU | Video stays at the site; only typed events leave; 36.6 FPS per box at low power |
| [002](002-one-event-contract-over-mqtt.md) | One event contract over MQTT 5 | Five source types, one validation path; delivery confirmed end to end, stored once |
| [003](003-four-agents-in-langgraph.md) | Four agents in LangGraph | One job per agent; code decides what can be measured; checkpoints and pause for approval |
| [004](004-confidence-by-evidence-fusion.md) | Confidence from evidence fusion | Log-odds over documented source reliabilities, every contribution shown |
| [005](005-policy-rag-with-enforced-rules.md) | Clause-level policy retrieval, rules in code | Citations point at exact clauses; retrieval chosen by measurement; rules checked, not prompted |
| [006](006-human-authority.md) | People approve what affects the public | Life-saving dispatch never waits; escalation proceeds after 3 minutes; diversions, flights and downgrades wait for a person |
| [007](007-postgres-as-the-backbone.md) | Postgres as the one store | Events, vectors, text search, jobs with leases, checkpoints and live updates in one system |
| [008](008-drone-as-physical-ai.md) | The drone as Physical AI | Recommended by agents, launched by a person, limits enforced at the edge |
| [009](009-fine-tuned-aerial-detector.md) | A detector fine-tuned for the aerial view | 0 vehicles from above with COCO; 3 cars and the truck after 22 minutes of fine-tuning |
| [010](010-llm-behind-one-interface.md) | Language models behind one interface | Repair, fallback model, circuit breaker, rule templates; on-premises option |
| [011](011-containers-and-helm.md) | Containers, Compose and Helm | Same images on a laptop, in a city data centre and in the cloud |
| [012](012-open-source-leveraged.md) | Leverage open source; Metro AI Suite mapping | What we used, what we built, and how Intel's reference fits underneath |

Model details: [`docs/models.md`](../models.md).
