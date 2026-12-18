# 002. One event format for every source, carried over MQTT 5 with end-to-end confirmation

**Status:** accepted (day 1; delivery guarantee strengthened after a failure test)

## Context
Five kinds of source must reach the same reasoning: cameras, drones, environmental sensors, 911/CAD dispatch, and citizen reports. Edge links are unreliable. A lost "collision" event is a missed emergency; a duplicated one is a phantom incident.

## Decision
- **One contract**, `CityEvent` (Pydantic, `contracts/`): source, type, location, time, confidence, payload, optional keyframe reference. A new source is one producer of this JSON shape.
- **MQTT 5** between edge and centre: light, standard for IoT, and what Intel's Metro AI Suite also uses. Workers share the load with a shared subscription.
- **Delivery is confirmed end to end**, not by the broker: the edge keeps each event in an on-disk outbox until the worker reports it **stored**. The worker writes with the event id as the key, so a resend is harmless (at-least-once delivery, exactly-once storage).
- Liveness by heartbeat: no status for 30 s means offline. Retained messages are not used, because MQTT 5 never delivers them to shared subscriptions.

## Alternatives considered
| Option | Why not |
|---|---|
| Rely on QoS 1 broker acknowledgement | A failure test lost 6 of 6 events: Mosquitto does not restore shared subscriptions after a restart, yet the edge had its acknowledgement |
| Kafka from the edge | Heavy for roadside devices; fits better between broker and storage at very large scale (see 007) |
| HTTP POST per event | No offline buffering, no fan-out, polling for commands back to the edge |

## Consequences
- Under failure (broker down at start, one worker down, database down, edge restarted) every event was stored once: 58 rows, 58 distinct ids. After the outbox fix the broker-restart test stores 6 of 6.
- The same channel carries commands back to the edge (drone tasks, upload jobs).

## Evidence
`contracts/`, `edge/edge_node/publisher.py`, `centre/cognicity/worker.py`.
