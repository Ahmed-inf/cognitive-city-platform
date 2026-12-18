# Development log

What was built each day, why, and what was measured. Numbers here are from real runs on this machine.

Machine: Intel Core Ultra 7 265K (NPU "Intel AI Boost", Intel iGPU), RTX 4090, 31 GB RAM, Windows 11 + WSL2 Ubuntu 24.04, Docker Desktop 4.102 (engine 29.10.1), OpenVINO 2026.5.1.

---

## Day 1 — 14 December 2026

### Repo layout

v1 was moved to `_v1/` (ignored by Git, kept as reference). New layout, one uv workspace, one lock file:

```
contracts/   CityEvent: the one message format between every source and the centre
edge/        edge node (Windows host, OpenVINO on the NPU)
centre/      operations centre (api, worker, migrate: one image, three roles)
deploy/      Dockerfile, compose config (Helm and GKE come on day 5–6)
docker-compose.yml, .env.example, .dockerignore
```

Why a shared `contracts` package: the edge and the centre must agree on the event format. One Pydantic model, imported by both, tested once. A breaking change fails the tests on both sides.

### Edge node

`frame → YOLO11 (OpenVINO, NPU) → ByteTrack → rules → CityEvent + 5 keyframes → MQTT`

| Choice | Why |
|---|---|
| OpenVINO IR run directly (own letterbox + NMS) | No PyTorch or Ultralytics at runtime on the edge box; small, fast install |
| NPU | Frees CPU and iGPU; it is the Intel story; works natively on Windows (not in WSL2) |
| YOLO11s instead of 11n | Measured: same NPU latency (~19–20 ms), finds more small vehicles |
| ByteTrack from Roboflow `trackers` (Apache-2.0) | `supervision` 0.33 removed its ByteTrack; `trackers` is its maintained successor |
| Speeds in box-heights per second | Same thresholds work near and far from the camera |
| Road zone per camera | Parked cars beside the road must not read as "stopped" |
| Keyframes at −2, −1, 0, +1, +3 s | What the vision model will look at for ambiguous events (day 2) |
| H.264 via `imageio-ffmpeg` | Browser-playable annotated video without a system ffmpeg install |
| Local JSONL log of every event | Store-and-forward if the uplink is down; demo evidence |

**Rules** (`edge/edge_node/rules.py`): stopped vehicle, collision suspected (two vehicles touching, at least one stopped suddenly on camera), congestion, pedestrian on road, person down, drone verification, plus a periodic traffic-flow count (context for the agents). Each event says whether its pattern was complete, which drives the VLM routing on day 2.

**Tests** (`edge/tests`, `contracts/tests`): 9 pass, synthetic tracks, no video or NPU needed, so they run in CI. They caught a real ordering problem: in a two-car collision the slower car was reported as "stopped" before the collision pattern completed. Fixed with a 2 s grace period for vehicles touching another vehicle.

### Measured

Truck clip `hwy_fixed_cam.mp4` (1280×720, 24 fps, 26.75 s), YOLO11s FP16 on the NPU:

| Metric | Value |
|---|---|
| Inference latency p50 | 19.0 ms |
| Whole pipeline (decode, infer, track, rules, draw, H.264 encode) | 36.6 FPS (clip is 24 fps, so real time with headroom) |
| First `stopped_vehicle` event | t = 4.75 s (v1 measured 4.8 s with a different stack) |
| YOLO11s, Intel iGPU | 20.8 ms, 34.4 FPS (similar) |

### Honest findings

1. **The jackknifed red truck (the actual incident) is not detected** by YOLO11n or YOLO11s from the pole camera. It is small, far away and at an unusual angle. The camera still reports stopped vehicles around it. This is the "ambiguous" case: the vision model looks at the keyframes (day 2) and the drone view confirms.
2. **COCO-trained YOLO detects no vehicles in the top-down drone clip** (`hwy_drone_verify.mp4`): COCO has almost no overhead views. Fix options: fine-tune on VisDrone (aerial dataset, ~1–2 h on the RTX 4090, deploy on the NPU), or rely on the VLM for drone keyframes. The live Tello demo is unaffected: it looks at a person from a low, oblique angle, which COCO handles.
3. Windows Smart App Control blocks uv's generated `.exe` launchers. Everything runs as `python -m ...` instead.

### Operations centre (skeleton)

- One image (`deploy/docker/Dockerfile.centre`): multi-stage, dependencies from `uv.lock`, non-root user, health check. Roles: `api`, `worker`, `migrate`.
- `docker compose up -d --build` → Postgres 17 + pgvector, Mosquitto, migrate (one-shot), worker, api.
- Verified end to end: edge node on the Windows host → MQTT → worker → Postgres → `GET /api/events`, keyframes served at `/media/...`.
- Inserts are idempotent (`ON CONFLICT DO NOTHING`), because MQTT QoS 1 can deliver a message twice.

### Metro AI Suite spike

Not run yet. Intel's `setup.sh` needs no sudo; it needs Docker inside Ubuntu, which requires Docker Desktop's WSL integration for Ubuntu-24.04 to be switched on. Script ready.

### How to run what exists

```powershell
uv sync --all-packages
docker compose up -d --build
uv run python -m edge_node run --camera edge/cameras/cam-err-14-01.yaml --source data/videos/hwy_fixed_cam.mp4 --mqtt mqtt://localhost:1883
```
Then open `http://localhost:8000/api/events?triggers_only=true`. Add `--show` for a live preview window, `--fast` to process faster than real time.

### Aerial detector (fine-tuned the same evening)

**Problem:** COCO-trained YOLO11s found 0 vehicles in the top-down drone clip.

**Fix:** fine-tune YOLO11s (COCO weights as the start) on VisDrone2019-DET, the standard aerial benchmark (Tianjin University; 6,471 train / 548 val images, 10 classes; research licence, not redistributed). Trained on the RTX 4090, deployed on the Intel NPU as FP16 OpenVINO IR. Script: `experiments/train_aerial.py`; results: `experiments/results/aerial_finetune.json`.

| | Value |
|---|---|
| Training | 50 epochs, 640 px, batch 32, 0.36 h on the RTX 4090 |
| VisDrone val mAP50 / mAP50-95 | **0.378 / 0.221** |
| Per class mAP50-95 | car 0.53, bus 0.38, van 0.30, truck 0.24, pedestrian 0.18 |
| NPU inference on the drone clip | 17.2 ms p50, 39.3 FPS whole pipeline |
| Drone clip, COCO model | 0 vehicles |
| Drone clip, VisDrone model | 3 cars + the jackknifed truck (0.58) in the same frame; up to 7 vehicles tracked |

![COCO model on the drone clip](img/drone_coco_yolo11s.jpg)
![VisDrone model on the drone clip](img/drone_visdrone_yolo11s.jpg)

**The detector is now model-agnostic:** each model's class names are mapped to one canonical set (person, car, motorcycle, bus, truck; e.g. VisDrone `van` → car, `pedestrian`/`people` → person). The rules never know which model ran. Each camera config can name its own model; the drone uses the aerial one.

**Limits, stated plainly:**
- Trucks and trailers are VisDrone's weakest vehicle class; the blue truck and standalone trailers are still missed in some frames.
- The drone in this clip is flying, so "stopped" measured in image space is not reliable. For a moving drone, "stopped" comes from the VLM, not pixel motion. The live Tello hovers, so it is fine there.
- The jackknifed truck that the pole camera missed is exactly what the drone now sees: the fixed camera raises "stopped vehicles", the drone confirms the truck. This is the two-view story of the demo.

### Fixes found while restarting WSL (memory raised to 24 GB in `%USERPROFILE%\.wslconfig`)

- Postgres and Mosquitto had no restart policy, so they stayed down after Docker restarted; the API then hung on its database. Added `restart: unless-stopped`.
- The image's health check probes port 8000; the worker has no HTTP port, so it would always be "unhealthy". Disabled for worker and migrate (Kubernetes gets a proper liveness check on day 5).
- Data in the Postgres volume survived the restart.

### Gemini

Key verified. `gemini-4-hydrogen` answered a test call in 5.2 s; `gemini-embedding-2` returns 768-dimension vectors in 0.6 s. Both are the defaults in `.env.example`.

### Message delivery: from "QoS 1" to end-to-end confirmation

Reviewing what QoS 1 actually guarantees turned up three gaps: the edge gave up for the whole run if the broker was down at start, its local log was never replayed, and the worker could not run as two replicas (one fixed client id). Fixing them, a failure test found a fourth, bigger one.

**What changed**
- **Edge outbox** (`edge_node/outbox.py`): every event is appended to `data/edge_state/<camera>/outbox.jsonl` (fsync) before sending; a cursor file marks what the centre has confirmed. Outside `data/media`, because media is served over HTTP.
- **Edge publisher**: connects in the background and keeps retrying; sends the outbox in order, one event in flight; moves the cursor only when the worker confirms the event on `city/acks/<camera>`; resends after 10 s without confirmation.
- **Worker**: MQTT 5 shared subscription (`$share/workers/city/events/#`), one client id per replica (hostname), clean sessions, manual acks after the database write, then a confirmation to the source. On a database error it exits without confirming (compose and Kubernetes restart it).
- **Broker**: `persistent_client_expiration 1d`, so sessions of clients that never return do not queue messages forever (we had one left from the old worker id).

**Measured with Mosquitto 2.1.4 before the change (two workers, persistent sessions)**

| Case | Stored at once | Later |
|---|---|---|
| Both workers up | 10/10, split 5/5 | |
| One worker stopped | 5/10 | the other 5 were queued for the stopped replica until it came back |
| Broker restarted, edge reconnected before the workers | **0/6** | lost: shared subscriptions are not restored, though the edge got its QoS 1 PUBACK |

**After the change**

| Case | Result |
|---|---|
| One worker stopped | 10/10 at once (a stopped replica leaves the group) |
| Broker down for the first 7 s of a real-time run | 6/6 stored; the first event was resent once after 10 s because the workers had not resubscribed yet |
| Database down during a run | workers exit without confirming and restart; edge keeps 5 events; the next edge run delivers 5/5 |
| Duplicates after all resends | none: 58 rows, 58 distinct event ids |

**Why it matters:** a QoS 1 acknowledgement covers one hop. Reliability has to be checked end to end (Saltzer, Reed and Clark, "End-to-end arguments in system design", 1984). The same pattern is what cloud IoT services expect: AWS IoT Core and Azure IoT Hub offer only QoS 0 and 1.

**Known limits:** one edge process per camera (the outbox is not shared between processes); one event in flight per camera, which is plenty for incident events (a few per minute) but not for raw telemetry.

## Day 2 — 15 December 2026: knowledge base, RAG, correlation, the four agents

### Knowledge base (8 documents, about 12 pages, 200 clauses)
*Merged into 5 documents on day 4 to meet the brief's 3–5; clause ids in this log are the current ones (mapping in the day-4 entry).*

Added KB-03 (aerial drone verification), KB-04 (responder and public messaging), KB-05 (AI decision-support policy) and tightened KB-01 §3.4 and KB-02 §10.3. KB-05 is the important one: it writes down, as city policy, what the software must enforce (minimum severity by rule, citations, mandatory responders, at most two regenerations, degraded mode, the audit trail), so every safeguard in the code points at a clause.

### Retrieval (`centre/cognicity/rag.py`, migration 002)
- One chunk per numbered clause, id `KB-02 §10.2`, with the heading path prepended before embedding ("KB-02 ... > 3. Severity criteria > 3.2 High"). A clause is the unit people cite, so it is also the unit we retrieve and check.
- Hybrid search in Postgres: pgvector cosine (gemini-embedding-2, 768 dimensions, L2-normalised) and full-text search, top 20 each, fused with reciprocal rank fusion (k = 60). Full-text catches exact terms ("PM10", "998"); vectors catch paraphrase ("can the drone launch by itself").
- Planning retrieves per topic (responders, severity, escalation, messaging, diversion, smoke, drone): top 3 for each query, then the union, so one topic cannot crowd out the others. The clauses the rules themselves implement are always added, so they can always be cited.
- All queries for an incident are embedded in one API call: the free tier allows 100 embedding requests per minute, and ingest hit that limit until it waited the delay the API asks for.

### Events to incidents (`incidents.py`, migration 003)
- Correlation is code: a trigger event joins the nearest open incident with an event within 600 m and 15 minutes (KB-01 §2.3), else opens one. An advisory lock serialises correlation, so two reports of one crash arriving together cannot open two incidents.
- Storing an event and attaching it to an incident happen in **one transaction**. A first version used two; a crash between them would have made the redelivered message look like a duplicate and never reach an incident.
- Jobs live in Postgres (`FOR UPDATE SKIP LOCKED`); one queued analysis per incident, and new evidence slides its start by 3 s, so a burst of reports gives one run, not three.

### The agent graph (`agents/graph.py`)

```
perception -> investigation -> retrieve -> planning -> policy_check --(fails, at most 2 more)--> planning
   -> dispatch (life-saving, template, immediate) -> coordination (notify now, draft the rest)
   -> request_approval -> [await_approval: interrupt] -> release (send what was approved) -> report
```

| Step | LLM? | What it decides |
|---|---|---|
| Perception | for 911/citizen text, and for keyframes of *partial* camera patterns | one observation per event in one shape |
| Investigation | tool loop (nearby events, sensor history, traffic flow, weather; at most 4 calls) | hypothesis, and each piece of evidence labelled direct / consistent / conflicting |
| Confidence | no | log-odds fusion of documented source reliabilities with those labels (repeat events from one source count half, then a quarter) |
| Severity minimum, mandatory responders | no | KB-02 §10 and KB-01 §4 as code; each result names its clause |
| Planning | yes | actions, each citing retrieved clause ids |
| Policy check | no | citations exist and were retrieved; mandatory responders present; severity not below the minimum; diversion and drone recommended where required. Failures go back to Planning with the list, at most twice; then the rules complete the plan and it is flagged for manual review (KB-05 §6.2) |
| Dispatch | no | Red Crescent, Civil Defense and Traffic Police are alerted at once from a fixed bilingual template (KB-02 §5.1): this path does not depend on the model |
| Coordination | yes | sends plain notifications now; drafts the escalation notice, the diversion message, the drone tasking, the public advisory and VMS; the officer approves the exact text (KB-05 §3.5) |
| Approval | person | LangGraph `interrupt()`; state is checkpointed in Postgres, so any runner replica can resume it. Timeout after 3 min releases the escalation only (KB-02 §5.3); diversions, advisories and drone launch keep waiting (KB-05 §4) |
| Report | no | assembled from the state: type, severity and why, confidence and its contributions, evidence, actions with status, messages, sources |

**Degraded mode (KB-05 §7.1), tested with the model switched off:** reports are read by keywords, the hypothesis comes from the detection rules, the plan from the rule template, and life-saving dispatch is unchanged; the incident is flagged for manual review.

### First live run of the assignment example (gemini-4-hydrogen)
Congestion at Intersection A (camera rule) + smoke above threshold (roadside sensor) + a citizen's free-text report, replayed through the real ingest path (`python -m cognicity.scenario data/scenarios/assignment_example.yaml`):

- **Multi-vehicle collision, High, confidence 91 % (High)**, policy check passed on the first plan, 9 actions all cited, the investigation used all four tools.
- 5 model calls, 57.6 s of model time; one minute from the last report to the approval request.

Reading that report as an operator found five real defects, all fixed the same day:
1. The alert said "22 vehicles involved": the camera's queue count, not the crash. Vehicles involved now come only from sources labelled as direct evidence (2).
2. The Arabic alert carried English place names and the planner's long English action text, cut at 600 characters. Alerts now use the KB-04 §3.1 field order, Arabic place names from the city map, coordinates, and a short fixed bilingual request per agency (KB-04 §7.1 style).
3. Two identical messages to the same agency; now one message per agency and timing (KB-04 §3.3).
4. Plain notifications waited for the officer's approval; Coordination now runs before the pause, sends what needs no approval, and drafts the rest for approval.
5. A connection-pool race: four runner threads created four pools at start-up; the extra pools were garbage-collected inside their own threads. A lock fixes it.

### Gemini free-tier limits, measured
`gemini-4-hydrogen` on the free tier allows **20 requests per day per project**; one incident uses 5 to 8. The day's quota ran out during the second run. The fallback model took over, but each call first paid the SDK's 429 retries on the exhausted model (about 10 s per call). Fix: 429 is no longer retried blindly; a daily-quota error takes the model out of rotation for an hour, a per-minute one for the delay the API names. For the demo day, enable billing on the key (pay-as-you-go) or accept the fallback model.

### Live runs after the fixes
| Run | Path | Result |
|---|---|---|
| INC-1001 run 2 (6 events: the scenario replayed into the same incident) | host runner, fallback model | Nobody answered the approval: after 180 s the sweeper resumed it with "timeout". Diversion and drone tasking stayed *waiting for the duty officer*; the advisory draft was kept but not published (no approved diversion, KB-04 §5.3); responders alerted in run 1 were not alerted again; flagged for manual review. Confidence read 99 % because every source appeared twice: repeats count less (half, then a quarter) but still count, which is why demo replays use `--close-open`. |
| **INC-1002** (evidence: `docs/demo/assignment_example/`) | `docker compose`: API -> worker/incidents -> agents container -> API decision -> resume | **Multi-vehicle collision, High, 91 % (High)**, 8 actions all cited, policy check passed first time, the investigation called all four tools. The daily-quota breaker dropped the primary model after one 429 in 0.4 s; 6 model calls, 140 s of model time on gemini-3.5-flash; 145 s from the last report to the approval request; decision to final report in 0.5 s. |

Found in run 2 and fixed: the fallback model's plan had **no escalation**, and the check did not require one. KB-02 §3.3 does (Level 2, a multi-agency coordination cell, at High; §3.4 Level 3 at Critical). The check now requires it, and the rules add it, with the diversion and drone tasking, when the model is down or the plan keeps failing. The report summary is now written by code from the final action statuses; the model's summary was drafted before the decision and went stale ("pending approvals include...").

The INC-1002 report files were rebuilt from the run's checkpointed graph state with the final report builder (no new model calls; `regenerated_from_checkpoint: true` in report.json).

### Tests
41 pass (`uv run python -m pytest`): policy table for the severity minimum, mandatory responders, plan check, confidence (the example gives a High band; repeats discounted; conflict lowers), clause chunking of the real KB (unique ids), and the graph with a fake model: dispatch before approval, approval with the exact drafts, regeneration, a plan that keeps failing completed by the rules, full model outage, timeout, rejection, officer edit with partial approval.

### Run it
```
docker compose up -d --build --scale worker=2          # migrate, kb ingest, workers, agents, api
uv run python -m cognicity.scenario data/scenarios/assignment_example.yaml --api http://localhost:8000 --close-open
curl http://localhost:8000/api/incidents/INC-1002/report.md
curl http://localhost:8000/api/incidents/INC-1002/trace
```

## Day 2, evening (15 December): BM25, a reranker, nearby activity, schema repair

### Retrieval: BM25 + reranker, chosen by measurement
- **BM25 in SQL** (migration 004): a term table built from the tsvector Postgres already stores, then Okapi BM25 (k1 1.2, b 0.75, Lucene's IDF) in one query. Same English stemmer and stop words; no extension, so it runs on managed Postgres too (ParadeDB would need its own image; `rank_bm25` in Python would keep the index in each process's memory). 0.6 ms per query.
- **Reranker** (`cognicity/rerank.py`): `cross-encoder/ms-marco-MiniLM-L6-v2` from Hugging Face, pinned to a revision, SHA-256 checked, converted from ONNX to OpenVINO IR FP16 (45 MB) at image build. 72 ms for 20 candidates on CPU; the same IR runs on an Intel GPU or NPU.
- **Test set** (`experiments/retrieval/`): 46 questions with hand-labelled clause ids; 12 configurations; Hit@1, Recall@3/5, MRR@10; paired bootstrap intervals.

| Configuration | Hit@1 | Recall@3 | MRR@10 |
|---|---|---|---|
| Full-text ts_rank_cd (before) | 0.46 | 0.55 | 0.61 |
| BM25 | 0.61 | 0.69 | 0.70 |
| Dense, gemini-embedding-2 | 0.89 | 0.95 | 0.94 |
| Full-text + dense, RRF (before) | 0.76 | 0.83 | 0.85 |
| BM25 + reranker, no embeddings | 0.80 | 0.82 | 0.85 |
| **Shipped**: BM25 + dense candidates, reranker, final RRF with dense x2 | **0.91** | **0.96** | **0.95** |

What it says: BM25 beats the old ranking (+0.10 MRR, interval excludes zero). Equal-weight fusion *hurts* a strong embedding. The shipped design ties with dense alone at n = 46 (+0.02, interval includes zero; the weight was chosen on this set), and it is the most robust: without embeddings it still reaches 0.85.

### nearby_events: the whole neighbourhood, for cause and effect
Before: other trigger events within 600 m (mostly empty, since those already belong to the incident), with the instruction "look for corroborating or conflicting reports". After: other **incidents** and reports of **any type** within 1.5 km by default (up to 3 km, 2 hours), each with distance, compass direction, timing and owning incident. The prompt now separates three things:
- evidence: only this incident's own reports count toward its confidence;
- relation labels: *conflicting* only for contradictions at the same place and time (a camera showing free flow), never because an event is of a different type; a cause or an effect is *consistent*;
- links: `related` (cause / consequence / same cause) to other incidents, kept only if the tool returned them (as citations must be retrieved); a link adds a retrieval query for secondary-incident risk (KB-01 §7.2).

Live checks found two problems: a wrong column name hidden by a mocked unit test (now `test_sql.py` runs every query against the real schema), and the investigation correctly linking a new incident to the previous demo replay's identical reports (replays are now archived and leave the operational picture).

### One repair turn for invalid structured output
An answer that fails the Pydantic schema is sent back once to the same model with the validation errors; only then the fallback model, then rules. Tested with a stubbed API (`test_llm.py`).

### Gemini quota
The 429 we hit names `generate_content_free_tier_requests` (quota id `...PerModel-FreeTier`): the key in `.env` belongs to a project on the free tier. A key from the Tier 1 project removes the 20-a-day limit.

### Evidence regenerated (INC-1005, gemini-4-hydrogen)
Multi-vehicle collision, High, 91 %; 5 calls, 0 failed; policy check passed first time; `nearby_events` found nothing else within 2 km. Model time was 236 s today against 58 s yesterday for the same calls: provider latency varies, which is one more reason life-saving dispatch never waits for the model.

49 tests pass.

---

## Day 3 — 15–16 December 2026: operator console, chat, drone, video upload, all scenarios live

### What the operator has now
One web page at `http://localhost:8000/` (React 18 + Vite 6 + Tailwind 4 + MapLibre, served by the API container):
- **Map** of Riyadh (Carto dark-matter tiles) with cameras, sensors, facilities, incidents (pulsing, at their own coordinates) and the drone while it flies.
- **Incident list** (Open / All / Alerts) and **incident detail**: header with confidence bar, the **approval card** (one checkbox per gated action, the exact drafts, a countdown to the KB-02 §5.3 timeout, approve / edit / reject), and tabs Assessment, Evidence (keyframes, relation, why), Plan (actions with their clauses, messages sent and held, VMS, advisory) and Audit trace.
- While approval is pending the Assessment tab shows a **draft report** (marked DRAFT), so the officer sees the evidence and the sources behind what they approve. The final report replaces it after the decision.
- **Drone tab**: Request drone, the live MJPEG feed (REPLAY or LIVE tag, boxes drawn by the edge), LAND NOW, flight records.
- **Video upload tab**: pick a file and a camera profile; the edge processes it on the NPU, the live feed shows while it runs, the annotated clip plays when done, events open incidents like any camera.
- **Scenarios tab**: the four scenario files with a one-line "what to expect", Run, paced replay, Reset demo.
- **Assistant** (chat) over the right column.

Live updates: Postgres triggers `pg_notify('city', ...)` on events, incidents, trace, drones, missions and upload jobs (migration 005). The API holds one `LISTEN` connection and fans messages out over a WebSocket (`/ws`). Messages are hints ("incident INC-1012 changed"); the browser refetches what it shows. NOTIFY is delivered only on commit, so the page never sees uncommitted state; on reconnect the browser gets `resync` and refetches everything.

### Operator assistant (`centre/cognicity/chat.py`, `POST /api/chat`)
- `gemini-3.5-flash` (fast; falls back to the main model), manual tool loop, at most 4 tool calls.
- Tools: `search_policy` (1–3 queries, one per topic of the question), `read_clauses` (a clause another clause refers to), `list_incidents`, `get_incident`, `recent_events`, `drone_status`.
- Every citation in the answer must be a clause the tools returned in this turn; anything else is removed and listed as dropped (same rule as the planner). Every turn is logged in `chat_turns`.
- It cannot act: it tells the operator which console action does what they ask.

### Drone verification ("Request drone")
- Centre: `POST /api/drone/missions` checks the operator, the incident (open), the drone (heartbeat in the last 30 s) and that no flight is active (a unique partial index guarantees one active flight per drone), then publishes a `DroneCommand` over MQTT QoS 1. The mission is a row in `drone_missions`, the flight record of KB-03 §15.1.
- Edge (`edge/edge_node/drone.py`, `service.py`): the bridge flies a state machine with the KB-03 limits in code, on the edge, so they hold even if the centre or the network is gone. Take-off only above 35 % battery; land at 30 %; 60 s flight limit for the indoor unit; video lost → hover at 5 s, land at 15 s; commands older than 30 s refused; observe 10 s before a verdict; one verdict, or "inconclusive" if nothing was seen. Whatever happens in flight, the `finally` block lands the drone. MQTT Last Will publishes "offline" if the edge process dies.
- The verdict is an ordinary `drone_verification` event; it joins the incident and triggers a re-analysis.
- Tello EDU over the raw SDK (UDP 8889 commands, 8890 state, 11111 H.264 video decoded by OpenCV's FFmpeg). `--drone replay` plays a recorded drone clip through the same pipeline when no drone is connected.

### Video upload (`centre/cognicity/uploads.py`, `POST /api/uploads`)
File and camera profile → saved under `media/uploads/<job>/` → `EdgeJob` over MQTT to the edge site → the edge downloads it, runs the pipeline faster than real time, streams the live preview, reports progress and the annotated clip. Measured: 642 frames (26.8 s of 1280×720 video) in 19.2 s, 33.4 fps, YOLO11s p50 19.1 ms on the NPU; three `stopped_vehicle` events opened an incident that appeared on the map.

### Scenarios (`data/scenarios/`)
| Scenario | What it shows | Live result (gemini-4-hydrogen) |
|---|---|---|
| `assignment_example` | The brief's example input | Multi-vehicle collision, High, 91 %; approved in the console; drone verdict joined; run 2: 100 %, no repeated approvals, no second flight |
| `secondary_collision` | A crash, then a rear-end crash in its queue 1 km south | Two incidents; the second linked to the first as **cause** ("caused the stationary queue involved in this secondary collision") |
| `dust_storm` | PM10 above 600 µg/m³ on the Northern Ring Road | Dust storm, High (KB-02 §10.2), 90 %; advisory and escalation; **no drone** (KB-03 §11.1 forbids outdoor flight at that PM10) |
| `unconfirmed_report` | One citizen reports a car fire; sensor and camera show nothing | Vehicle fire, High, **24 % (Low)**; Civil Defense dispatched with "confidence Low (verification pending)"; drone verification recommended |

### Fixes and design changes found by running it
- **Re-analysis asked again for approved actions.** Run 2 (after the drone verdict) re-requested the same diversion and escalation. Now the release step records what a person approved; a later run carries an approval over when it is the same kind of action for the same agency at the same or a lower severity. A higher severity (Level 2 → Level 3) asks again.
- **A second drone flight was recommended after the drone had verified.** The plan check now drops `drone_verification` once drone footage supports the incident; an inconclusive flight still allows one.
- **Dust and drones.** KB-03 §10.1 asked for a flight at Medium and above; KB-03 §11.1 forbids flying at PM10 ≥ 600. The check now enforces the no-fly rule and no longer demands a flight in heavy dust.
- **The unconfirmed report.** First run: 65 %, with a diversion recommended, because readings the investigation looked up (clean air, moving traffic) never entered the confidence; only incident events did. The investigator can now cite looked-up readings as `consistent` (+0.35) or `not_observed` (−0.35, an absence weakens a report without disproving it). Code keeps a reading only if a tool really returned that source and it is not already an incident event. Second run: the model called it a "false alarm, 16 %", which is incoherent and closes it without verification. KB-02 §10.4 says an alarm is false only once video disproves it, so code now keeps the reported type (with the evidence turned round) until a drone or a camera image has looked. Third run: vehicle fire, 24 %, Low, verification requested.
- **A queued analysis reopened archived incidents** (`start_run` set any incident to "analysing"). It now runs only for open incidents.
- **Scenario payload** sent `vehicles: 2` where the edge sends a list of classes; perception crashed. Both forms are accepted now, and the scenarios send the edge's form.
- **Replay drone battery** drained from service start, so after ten minutes it refused every flight (correctly, by the 35 % rule). It now drains in the air and recharges on the ground, like a docked drone.
- **Chat** spent all four calls on one half of a two-part question → `search_policy` takes one query per topic, and `read_clauses` reads a clause another one refers to. KB-05 §4's heading ("What always requires a human") was aligned with the other documents' wording ("duty-officer approval"); its clauses moved from below rank 15 to ranks 7–12 for "actions that require duty officer approval".

### UX pass: walking through the console as a duty officer (1440×900, then 1366×768 and 1280×800)
Every screen was used the way an officer would, start to finish. What did not make sense, and what changed:

| Found | Changed |
|---|---|
| Clicking an assistant suggestion blanked the page ("h is not a function") | An effect returned `scrollIntoView()`'s Promise, which React called as a cleanup. Effects now have bodies, and an error boundary keeps the console usable if a panel ever fails |
| Approving "Drone verification" did not fly the drone, but the report said "sent" | Approving it *is* the operator's one-action flight confirmation (KB-03 §10.4), so the API launches the flight; if the drone is offline the approval stands and the console says why and what to do |
| The approval card squeezed the assessment into about 90 px | Header fixed; approval, drone box, sticky tabs and content scroll as one column |
| The approval card did not say what had already gone out | "Already dispatched: Red Crescent, Civil Defense, Traffic Police (KB-02 §5.1)" and "Already notified" above the checkboxes |
| "Analysing…" for 50 s with no sign of life | A live agent stepper from the audit trace: ✓ Perception ✓ Investigation ● Policy search ○ Planning … |
| The summary was one dense paragraph | "Situation" (the assessment) and "Actions taken" / "Done so far" (grouped lists) |
| Alerts were a raw list including archived replays | Alerts show the incident they joined and its status, click through, and archived replays are left out (`GET /api/alerts`) |
| LAND NOW was red and live with the drone parked | Enabled and red only during a flight |
| Blank right column on first open; empty list pointed to the wrong tab | A start panel (open incidents, drone status, buttons for scenarios and uploads); the empty list opens the Scenarios tab |
| No map legend | Legend for cameras, sensors, facilities, incident severity and the drone (top-left, clear of the attribution at 1280 px) |
| Jargon: `llm_text`, `rule`, `after_approval`, `not_observed`, raw responder ids | Plain words ("AI read the text", "edge rule", "sent after approval", "not seen", "Saudi Red Crescent (997)") |
| `[KB-01 §4.3, KB-05 §3.4]` shown as raw text; every badge amber | One citation chip per clause; amber only for things that need attention |
| The assistant dropped correct clauses (KB-02 §5.1) as "unverified" | Clauses on the incident's own plan and sources count as retrieved when it reads the incident; it also gets the situation, severity reasons and evidence |

### QA pass: wrong inputs, failures, restarts
| Case | Before | Now |
|---|---|---|
| A file that is not a video, renamed `.mp4` | The upload worker thread died silently (`SystemExit` is not an `Exception`); the job stayed "running" and every later upload queued behind it | `SourceError` fails the job with the reason; the queue keeps working (tested with a real clip straight after) |
| The edge box stops in the middle of a job | "running" for ever | A running job silent for 120 s (progress comes every second) is shown as failed; a late real status still wins |
| Demo reset while an analysis is running | The run finished and wrote its status over "archived"; the next replay's alerts joined the old incident | Run writes skip archived incidents |
| Agents container restarted mid-analysis | The claimed job was never picked up again; incident stuck at "analysing" | Jobs are leases (10 min, max 3 attempts); on SIGTERM the runner finishes what it can (compose `stop_grace_period: 90s`) and hands back the rest; an interrupted decision continues from its last checkpoint |
| Approval timeout | Report said "Sent after the duty officer's decision" | "Sent when nobody decided in time (KB-02 §5.3)" |
| Blank officer name, blank chat question | Accepted by the API | 422 (whitespace stripped; KB-05 §8.1 needs a named person) |
| 11th question in one assistant session | Would fail: the console sent the whole history, the API takes 20 turns | Last 12 answered turns only; failed answers are not sent back as context |
| Double click on Approve | — | One decision recorded (button locks; the API accepts a decision once) |
| Drone offline at approval | — | Approval recorded, notice explains, "Request drone" launches it once the edge is back (tested) |
| WebSocket drop (API restarted) | — | "reconnecting" → "live", then a full refetch |
| Unknown incident / scenario / camera, bad pace, bad event | — | 404 / 422 with a readable reason |

### Measured today (gemini-4-hydrogen unless stated)
| Step | Mean (min–max) |
|---|---|
| Perception call (text or vision) | 9.2 s (2.7–25.4) |
| Investigation call | 6.4 s (1.7–45.4) |
| Planning call | 13.9 s (5.4–17.9) |
| Coordination call (bilingual drafts) | 21.1 s (6.2–25.7) |
| Alert → approval card on screen | 45–55 s |
| Approval → incident active, final report | under 1 s |
| Drone request → verdict event → run 2 finished | about 60 s (10 s observation + 49 s analysis) |
| Chat answer (gemini-3.5-flash, 5 calls) | 11.7 s (10.6–12.7) |

Life-saving dispatch does not wait for any of this: it goes out from a fixed template as soon as the plan passes the policy check.

### Tests
Centre 65 (graph with a fake model incl. approval carry-over, no second flight, looked-up readings, the false-alarm rule, the timeout wording; policy incl. the dust no-fly rule; chat citation filtering and the incident tool; HTTP behaviour of decisions, drone launch on approval and input checks; flight records, upload status, stale jobs, job leases, NOTIFY trigger and the archived-incident guards against the real schema), edge 20 (incl. 10 drone-bridge safety tests and the unreadable-video case). Windows Application Control blocks psycopg's binary on the host, so centre tests run in Linux:

```powershell
docker compose run --rm test
```

### Tello EDU setup (one time, the user types the Wi-Fi password)
1. Join the PC to the Tello's own Wi-Fi (`TELLO-xxxxxx`), then put it in station mode so it joins the router the PC is cabled to:
   `uv run python -m edge_node tello-station` (asks for SSID and password; nothing is stored).
2. Find it on the LAN: `uv run python -m edge_node tello-find`.
3. Run the edge with it: `uv run python -m edge_node serve --mqtt mqtt://localhost:1883 --drone tello --tello-ip <ip> --device NPU`.
4. Windows asks once to allow Python on the network (UDP 11111 for video): allow on private networks.

### Run it
```powershell
docker compose up -d --build
```
```powershell
uv run python -m edge_node serve --mqtt mqtt://localhost:1883 --drone replay --device NPU
```
Then open `http://localhost:8000/`, type an operator name, and run a scenario from the Scenarios tab.

## Day 4 — 16 December 2026: knowledge base to 5 documents, evidence, decisions, diagrams, briefs, presentation

### Knowledge base: 8 documents merged into 5 (the brief asks for 3–5)
Same 200 clauses and the same text; only the packaging and the numbering changed. Each merged document keeps its first part as it was and adds the second as "Part B", renumbered after it, with its generic headings given context ("Purpose" → "Severity classification: purpose") so retrieval still knows what a clause is about.

| Before | After | Section numbers |
|---|---|---|
| KB-01 Traffic Incident Response Procedures | KB-01 Traffic Incident Response Procedures | unchanged (1–8) |
| KB-04 Traffic Diversion and Road Closure Rules | KB-01 Part B | +8 (9–16) |
| KB-02 Emergency Escalation Guide | KB-02 Emergency Escalation Guide | unchanged (1–7) |
| KB-03 Incident Severity Classification Matrix | KB-02 Part B | +7 (8–13) |
| KB-05 Environmental Hazard Response Protocol | KB-03 Environmental Hazard and Aerial Verification Protocol | unchanged (1–7) |
| KB-06 Aerial Drone Verification Operations | KB-03 Part B | +7 (8–15) |
| KB-07 Responder and Public Messaging Standard | KB-04 | unchanged |
| KB-08 Automated Decision Support Policy | KB-05 | unchanged |

How it was done safely:
- One regex pass rewrote every citation form in use (`KB-06 §4.4, §5`, `KB-08 section 7.1`, the API's `(KB-06 3.4)`) in 36 files, so no id could be renumbered twice. Applied migrations were left as they were (comments only; migrations are never edited once applied).
- A check parsed the new documents with the real chunker and confirmed that every clause cited anywhere (code, tests, prompts, scenarios, console) exists. The only miss is `KB-09 §1.1`, the fake clause tests use to prove invented citations are dropped.
- Ingestion now **removes documents that left the folder** (it used to leave them searchable), and refuses an empty folder rather than emptying the knowledge base. A new test keeps the corpus within the brief: 3–5 documents, 4,500–10,000 words.
- The two documents the brief names in its example output keep their exact titles: *Traffic Incident Response Procedures* and *Emergency Escalation Guide*.

Retrieval re-measured on the merged corpus (`experiments/retrieval/RESULTS.md`, 46 questions):

| | Hit@1 | MRR@10 |
|---|---|---|
| Dense alone, before → after | 0.891 → 0.935 | 0.937 → 0.961 |
| As shipped (dense ×2 + reranker), before → after | 0.913 → 0.913 | 0.953 → 0.947 |

Dense alone gained from the clearer headings. The shipped pipeline is now 0.013 MRR under dense alone, inside the noise (95% interval −0.067 to +0.035), where before it was 0.016 over, also inside the noise. The reason to keep the reranker never was that gain: it is the fallback (MRR 0.85 without embeddings, against 0.57 for plain full-text). The eval's interpretation text is now computed from the numbers, because the old fixed sentence ("never worse than dense alone") had become untrue.

`data/sample_inputs/README.md` still described v1 (`backend/app.cli`); rewritten for the current scenarios, clips, city model, camera profiles and knowledge base.

### Evidence runs found six faults; all fixed
Running every scenario end to end for the evidence set, rather than one at a time in the console, surfaced problems the unit tests had not:

| Found | Cause | Fix |
|---|---|---|
| The scenario CLI waited forever on the two-incident scenario | It followed only the first incident it opened | It follows every incident the scenario opens, decides each one, and finishes when every report covers its events and every launched flight has ended |
| A scripted approval never flew the drone | The flight was launched by the API endpoint only | One function, `drone.record_decision`, records the decision and launches the flight for the API and the CLI alike |
| Every replayed flight showed the same crash clip | The replay driver had one clip | The city model names a recorded view per location (`drone.replay_clips`); a flight to INT-B shows normal traffic there |
| A re-analysis turned a High incident into a Low false alarm on its own | Run 2's plan replaced run 1's | Downgrades are held for the duty officer as a reclassification item (decision 006) |
| The list showed 92 % and the detail 91 % | Python rounded half to even, the console half up | The percentage is computed once, half up, from the stored score |
| A confirmed false alarm left three agencies on their way | Nothing sent the stand-down KB-04 §8.1 requires, and the final report listed only the last run's plan, so the run-1 dispatches disappeared from it | Once the officer confirms a reclassification, every agency alerted in an earlier run that the new plan does not need gets a stand-down from a fixed bilingual template (id, time, reason); the report lists them under "Stood down" |

One more found while writing this up: a report said the drone action was "sent after approval" even when the drone was busy and never flew. The flight result is now recorded with the decision itself (the client cannot set it), and the report says "Approved, but the drone could not fly: drone-tello-01 is already on a flight". If the decision arrives too late to count (the timeout decided first), a flight it launched is landed again.

That change failed on its first live run, and the unit tests had passed: the launched mission record carries timestamps, the decision is stored as JSON, so storing it raised. The drone took off and the decision was not recorded. The tests had stubbed the mission as `{"mission_id": "M-1"}`. Now the decision keeps only the mission id, a flight is landed again if the decision cannot be stored, and the test stores the decision as JSON with a real timestamped mission, as the database does.

The scripted officer of the unconfirmed-report scenario approved everything offered, diversion and escalation included, for a report nothing else confirmed. An officer would fly first and decide on what the drone shows. A scenario's `decision` can now be a list, one decision per approval request in order, and `approve_kinds` approves only the offered actions of those kinds: run 1 approves only the flight, run 2 only the reclassification, each with its own note.

Tests: centre 79 passed, edge 21 passed.

### Diagrams
`tools/design/` draws the seven diagrams of the design package from code (one icon set, Lucide, ISC licence), light for documents and dark for slides, as SVG and 2x PNG: context, edge pipeline, agent graph, data flow, policy RAG, human-in-the-loop timeline and deployment. The timeline is not drawn by hand: it reads the recorded trace of the brief's example, so its times are the measured ones.

Drawing the RAG diagram from the code, not from memory, corrected it: the cross-encoder re-scores the 20 fused candidates, and the final order is a second fusion of that list with the dense list (weight 2). The first draft had the fusion after the re-ranker. The `rag.py` docstring still quoted figures from before the knowledge base was merged; it now matches `RESULTS.md` (0.947, against 0.808 and 0.57).

### The two briefs
`docs/submission/src/*.html` are the Phase 1 and Phase 2 briefs, written as a technical proposal: two A4 pages each, then appendices with the reasoning, the models, the trace and the screenshots. `node tools/design/print.mjs` prints them to PDF with the installed Edge and fails if any page overflows or an image is missing, so a long sentence cannot silently push a figure off the page. Every number in them was checked against the recorded runs; checking found the model time per analysis was 39 s (run 1) and 59 s (run 2), not the "about 55 s" first written.

### The design package deck
`docs/submission/src/03_design_package.html` is the deck: 22 slides and three appendix slides at 16:9, each with speaker notes. It opens with the constraints and a table mapping every requirement of the brief to the slide or file that meets it. `print.mjs` prints it to PDF like the briefs, and `tools/design/slides_to_pptx.py` turns the rendered slides into `03_design_package.pptx` with the notes, one full-slide picture per slide. The PowerPoint file is image-based: this machine has no PowerPoint or LibreOffice to check that an editable deck would lay out correctly. The first palette, navy with indigo and sky-blue accents, was hard to read; diagrams, briefs and deck now share a neutral graphite (dark) or white (light) background, with one non-blue hue per layer (`TONES` in `tools/design/lib.mjs`).

## Day 5 — 17 December 2026: README, CI, Helm chart, liveness, demo video

### README and video sources
`README.md` is new: what the submission contains and where each deliverable is, how to run the centre (compose), the edge (Windows host, NPU) and Kubernetes (Helm), tests, configuration, the main dependencies and the assumptions. `data/videos/SOURCES.md` still described v1 (DeepStream, a YouTube relay, Git LFS); it now lists the six clips as they are used, with format, role, configuration and source. One finding: the camera's `clip` in `riyadh.json` is a note, not a setting (nothing reads it); the table says so. `hwy_drone_approach.mp4` is used by nothing.

### Two faults found while preparing Kubernetes
| Found | Cause | Fix |
|---|---|---|
| A database outage could leave the agent runner running but analysing nothing | `claim_job()` sat outside the runner thread's `try`, so one connection error ended that thread for good; the approval-timeout thread had the same gap, and so did recording a failed job | Each loop catches the error, logs it and tries again (5 s); a failure that cannot be recorded leaves the job to its lease. Three tests (`test_health.py`) |
| Migrations could run twice at once | The worker applies migrations at start, and on Kubernetes the setup Job does too | `pg_advisory_lock` around the migration run |

### Liveness for the processes without HTTP
The worker and the agent runner touch a heartbeat file while healthy (`centre/cognicity/health.py`): the worker while it is connected to the broker (limit 120 s, so a short broker restart does not restart it), the runner while every analysis thread is alive (limit 30 s). `python -m cognicity.health <role> <seconds>` is the probe, for Kubernetes and now also for compose, where `docker compose ps` shows both as healthy. The API keeps `/healthz` and `/readyz`.

### Helm chart (`deploy/helm/cognicity/`)
One image, a role per command, as in compose: API and console, worker (2 replicas, MQTT shared subscription), agents (2 replicas, 90 s grace), a setup Job per release (migrations, then the knowledge base), and Postgres (pgvector) and Mosquitto for a single machine, each switchable to a managed service. Kubernetes has no `depends_on`, so every service waits in an init container: `python -m cognicity.migrate --wait` (`--kb` for the agents, which need the knowledge base). The Gemini key comes from a Secret the operator creates; the chart never holds it. Ports 8080 and 1884 so it runs beside the compose stack. On this machine Application Control blocks the unsigned `helm.exe`, so Helm 4.3.3 runs in a container (`alpine/helm`). Its first render found two faults: every pod carried a duplicated label, and the containers loaded the whole Gemini Secret as environment variables, so any other entry in it could override a setting; now only `GEMINI_API_KEY` is read from it. `helm lint --strict` passes and CI runs the same version.

### CI (`.github/workflows/ci.yml`)
Lint; centre tests on a fresh Postgres; edge tests; the centre image; `helm lint` and `helm template`. Rehearsed first in Linux containers on a clean copy of the tree (no ignored files, so no downloaded models) against a new database. That found two things the compose tests could not: the BM25 test needs a loaded knowledge base, and loading one needs the embedding API. `centre/tests/ci_seed_kb.py` loads the real clauses and BM25 terms with zero vectors, and refuses a database that already has a knowledge base; the test now skips with a reason where the knowledge base is empty. OpenCV needs three system libraries on a slim Linux (`libgl1 libglib2.0-0 libxcb1`), installed in the edge job.

### Demo video (`docs/demo/cognicity_demo.mp4`)
`node tools/evidence/capture.mjs video` records the brief's example live, with captions, in 3 min 37 s of real time. Playwright's own recorder needs a separate ffmpeg download, so the script records the browser's screencast at 10 frames per second and encodes with the ffmpeg the edge pipeline already ships (`imageio-ffmpeg`). The first take covered the drone's live feed with the caption bar and the second kept "the drone flies" on screen after it had landed; captions now sit over the map and follow the flight's state.

### On Kubernetes (`docs/evidence/kubernetes/`)
Docker Desktop built the cluster with kind (Kubernetes 1.36, one node, containerd). Its node does not see Docker's images, so the three images are exported and imported into the node's containerd; Helm runs in a container on the cluster's Docker network. The Gemini Secret holds only `GEMINI_API_KEY`, created from a manifest built in memory, so the key was never printed or written to a file. The install came up in 30 s, the setup Job loaded the knowledge base (200 clauses), and the brief's example gave Multi-vehicle collision, High, 92%, as in compose. `helm upgrade` ran a new setup Job (no migrations, knowledge base unchanged) and left the running pods alone.

Deleting the Postgres pod, to test today's runner fix, found two more faults:

| Found | Cause | Fix |
|---|---|---|
| After the database came back, the runner still could not get a connection for 35 s | The pool handed out its idle connections without checking them, and the restart had killed them all | `check=ConnectionPool.check_connection`. Test: kill the pool's only connection from the server side, then use the pool (fails without the check with `AdminShutdown`) |
| In the second drill one agents pod stayed stuck for over a minute while the other recovered | Its reconnect went out while the database Service still pointed at the deleted pod's IP. The kernel kept resending to that address (`SYN_SENT`, 10 retransmissions, seen in `/proc/net/tcp`), and with no connect timeout the pool waited and opened nothing else | `connect_timeout=5` and TCP keepalives on every connection the centre opens: both pools (the LangGraph checkpointer had its own, unchecked) and the live-updates listener. Test: a connection to an address that never answers gives up within seconds |

With both fixes, three rounds of the drill: the console is back within 5 s, every pod's last error is within 3 s of the new database pod being ready, no restarts; the brief's example then runs again at 92%.

Tests: centre 86 passed (also on a fresh database, as in CI), edge 21 passed (Windows, and Linux as in CI).
