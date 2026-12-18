# 007. Postgres is the one store: events, incidents, vectors, text search, jobs, checkpoints, live updates

**Status:** accepted (day 1–3)

## Context
A small operations-centre team has to run, back up and secure what we deliver. Each extra system (queue, cache, vector database, workflow store) adds failure modes and a security surface.

## Decision
One Postgres 17 with pgvector:
- events and incidents, with the event id as the idempotency key (002);
- knowledge base: clauses, vectors, BM25 term statistics;
- job queue with `SELECT … FOR UPDATE SKIP LOCKED`, **leases** and attempt counts: a job claimed by a container that dies is retried; on shutdown the runner hands back what it could not finish;
- LangGraph checkpoints (`PostgresSaver`);
- `LISTEN/NOTIFY` pushes changes to the API, which forwards hints to the console over WebSocket.

## Alternatives considered
| Option | Why not now |
|---|---|
| Kafka + Redis + a vector DB + Celery | Four systems for what one handles at city-pilot scale |
| Polling for console updates | Latency and load |

## When to change
If event volume outgrows one Postgres (sustained thousands of events per second), put Kafka between the MQTT broker and storage; the event contract (002) does not change, and neither do the edge or the agents. Postgres itself scales up first (managed HA, read replicas for the console).

## Evidence
`centre/cognicity/db/migrations/`, `centre/cognicity/worker.py`, `centre/cognicity/runner.py`; restart test in `docs/DEVLOG.md` (fixes found while restarting WSL).
