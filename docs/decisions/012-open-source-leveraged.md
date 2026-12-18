# 012. Leverage open source; what we built is the glue and the judgement

**Status:** accepted

## Context
The brief: "leverage and extend an existing open-source framework rather than building everything from scratch." Intel's own reference for this domain is the Open Edge Platform's **Metro AI Suite** (Apache-2.0).

## What we use
| Need | Open source used |
|---|---|
| Inference on Intel hardware | OpenVINO (detector, re-ranker) |
| Detector and training | Ultralytics YOLO11 |
| Tracking | Roboflow `trackers` (ByteTrack) |
| Messaging | Eclipse Mosquitto, paho-mqtt (MQTT 5) |
| Agent orchestration | LangGraph (+ PostgresSaver) |
| Storage, vectors, queue | PostgreSQL, pgvector, psycopg |
| API | FastAPI, Pydantic |
| Console | React, Vite, Tailwind, MapLibre GL, OpenStreetMap / CARTO tiles |
| Re-ranker | sentence-transformers MiniLM cross-encoder |

## What we built
The event contract and the edge rules; the four agents, their tools and prompts; evidence fusion; clause-level policy retrieval and the policy checks; the approval workflow; the drone bridge and its limits; the operator console; the evaluations.

## Metro AI Suite: how this maps (written analysis, not a hands-on trial)
Checked in `open-edge-platform/edge-ai-suites`, release 2026.2:
- **Smart Intersection**: DL Streamer Pipeline Server (detection, can use the NPU) → Intel SceneScape (multi-camera fusion, tracks, regions) → MQTT, with InfluxDB and Grafana. It covers the edge perception layer, our `edge-node`.
- **Smart Traffic Intersection Agent**: a FastAPI service that reads that MQTT stream and writes a summary with a small vision model. No multi-agent workflow, no policy retrieval, no approval.

| Brief requirement | Metro AI Suite | This platform |
|---|---|---|
| Camera detection and tracking at the edge | Yes | Yes (`edge-node`) |
| Congestion at an intersection | Yes | Yes |
| Collision, fire, pedestrian rules | No | Yes |
| Sensors, 911/CAD, citizen reports | No | Yes |
| Correlation into one incident | No | Yes |
| Four agents, RAG, cited recommendations | No | Yes |
| Severity, confidence, escalation, approval | No | Yes |
| Drone verification | No | Yes |

**Production path:** replace our Python detection loop with DL Streamer Pipeline Server and SceneScape where a site needs multi-camera fusion, and translate their MQTT messages into `CityEvent` with a small adapter. The agentic layer stays as it is. That keeps Intel's supported edge stack below and this platform's reasoning above, joined by MQTT.
