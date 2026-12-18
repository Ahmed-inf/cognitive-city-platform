# 003. Four agents in one LangGraph graph; code decides what can be measured

**Status:** accepted (day 2)

## Context
The brief asks for Perception, Investigation, Planning and Coordination agents, built with LangGraph or LlamaIndex. An incident workflow must be auditable after the fact, survive restarts mid-run, pause for a human for minutes, and keep working when the language model does not.

## Decision
One `StateGraph`, one node per agent plus small code nodes (retrieve, policy check, request approval, release, report). Each agent has one job, its own inputs, tools and failure fallback:

| Agent | Input | Output | Fallback if the model fails |
|---|---|---|---|
| Perception | Raw events | Typed observations (text read by the model; camera and sensor events by rules; ambiguous keyframes by the vision model) | Rules only |
| Investigation | Observations + tools (nearby events, sensor history, traffic flow, weather) | Hypothesis, related incidents, evidence relations | Rule-based grouping |
| Planning | Investigation + retrieved policy clauses | Type, severity, actions, each with citations | Rule template from the severity matrix |
| Coordination | Plan | Messages per agency, public advisory, what needs approval | Message templates |

**Rules where they can be measured, a model where they cannot.** Detection, tracking, correlation windows, confidence (004), minimum severity, mandatory responders and approval requirements (005, 006) are code. The model interprets free text and images and writes plans and messages.

## Why LangGraph
- State is explicit and checkpointed in Postgres (`PostgresSaver`): a run continues after a crash from the last finished node, so no message is sent twice.
- `interrupt()` pauses the graph for the duty officer for as long as needed, without holding a thread.
- Every node writes a trace record: the audit trail the console shows.

## Alternatives considered
| Option | Why not |
|---|---|
| One large prompt | Not auditable, one failure loses everything, no tool use per step |
| LlamaIndex Workflows | Allowed by the brief and capable; LangGraph's checkpointing and interrupt fit the approval step more directly |
| CrewAI / AutoGen (agents talking freely) | Conversation-driven control flow is harder to bound, test and audit for an emergency workflow |
| Google ADK | Same concepts (agents, tools, sessions, callbacks); not in the brief's list. Mapping in the design package appendix |

## Consequences
- Alert to approval card in 45–62 s with gemini-4-hydrogen; approval to final report under 1 s.
- Tested with a fake model: graph paths, fallbacks, policy repair (`centre/tests/test_graph.py`).
