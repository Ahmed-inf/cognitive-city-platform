# CogniCity: edge, agentic and physical AI for a Saudi cognitive city

By **Ahmed Ibnouf** · December 2026

CogniCity turns traffic cameras, environmental sensors, emergency calls and citizen reports into
verified, policy-grounded incidents. Detection runs on an Intel edge box where the video is recorded
(YOLO11s on the NPU with OpenVINO). Four AI agents in the operations centre (LangGraph) classify the
incident, choose actions and cite the city's policy for each one. A drone verifies what the cameras
could not, and a named duty officer approves everything that reaches the public.

![The solution at a glance](docs/diagrams/context.png)

## The submission

| The brief asks for | Where it is |
|---|---|
| Design package: architecture, agent design, RAG design, deployment strategy | [`docs/submission/03_design_package.pdf`](docs/submission/03_design_package.pdf) (also `.pptx`, with speaker notes) |
| Phase 1, solution design brief | [`docs/submission/01_solution_design.pdf`](docs/submission/01_solution_design.pdf) |
| Phase 2, agentic AI design | [`docs/submission/02_agentic_design.pdf`](docs/submission/02_agentic_design.pdf) |
| Phase 3, prototype (LangGraph, with a computer-vision pipeline) | `edge/`, `centre/`, `dashboard/` |
| Phase 4, policy RAG over 3–5 documents with cited sources | [`knowledge_base/`](knowledge_base/), `centre/cognicity/rag.py`, [`experiments/retrieval/RESULTS.md`](experiments/retrieval/RESULTS.md) |
| Source code with configuration and sample input | this repository; configuration and samples are listed below |
| Demo evidence: screenshots, terminal output, workflow trace, generated report | [`docs/evidence/`](docs/evidence/README.md), four scenarios |
| README: setup, dependencies, assumptions | this file |

The brief's example (congestion, smoke and a citizen's crash report at one intersection) comes out
as **Multi-vehicle collision, High, 92%**, then 100% once the drone's footage confirms it, with every
action cited: [`docs/evidence/assignment_example/report.md`](docs/evidence/assignment_example/report.md).

## Run it

### 1. Operations centre (Docker; Windows, macOS or Linux)

You need Docker Desktop (or Docker Engine with Compose v2) with about 8 GB of memory, and a Gemini API
key from a Google Cloud project with billing enabled (Tier 1). On the free tier the agents' model
allows 20 requests a day, and one incident uses 5 to 8.

```
cp .env.example .env          # then set GEMINI_API_KEY in .env
docker compose up -d --build  # Postgres + pgvector, Mosquitto, migrations, knowledge base, worker, agents, API
```

The console is at <http://localhost:8000>. The first build takes a few minutes: it builds the console
and downloads and converts the re-ranking model.

Run the brief's example (the duty officer's answers come from the scenario file; everything else is
the live platform):

```
docker compose exec api python -m cognicity.scenario data/scenarios/assignment_example.yaml --close-open
```

(`--close-open` closes incidents left open by an earlier run, so the replay opens a new one.)

The other scenarios are in [`data/scenarios/`](data/scenarios/): a secondary collision, a dust storm
and an unconfirmed citizen report. Watch them in the console while they run. Without the edge service
(step 2), an approved drone flight is marked failed after 30 seconds and the report says the drone did
not fly; the rest is unaffected.

### 2. Edge node (Windows or Linux; Intel NPU, iGPU or CPU)

The edge node runs on the host, not in Docker, so that OpenVINO can reach the NPU. You need
[uv](https://docs.astral.sh/uv/), which installs Python 3.12 and the locked dependencies, and the two
detector models in `models/` (not in git, as they are build outputs):

| File | What | How to get it |
|---|---|---|
| `models/yolo11s_fp16_openvino_model/` | YOLO11s, COCO weights, for pole cameras | In the submission ZIP; or in `experiments/`: `uv run yolo export model=yolo11s.pt format=openvino half=True`, then rename the output folder `yolo11s_openvino_model` to this name |
| `models/yolo11s_visdrone_fp16_openvino_model/` | YOLO11s fine-tuned on VisDrone, for the drone's view | In the submission ZIP; or `uv run python train_aerial.py` in `experiments/` (an NVIDIA GPU, about 22 minutes; downloads VisDrone, about 2 GB) |

From the repository root:

```
uv sync
uv run python -m edge_node devices      # lists NPU, GPU, CPU
uv run python -m edge_node serve --mqtt mqtt://localhost:1883 --drone replay --device NPU
```

`serve` runs uploaded clips from the console through the pipeline, flies the drone (here in replay
mode, with recorded aerial clips, labelled "replay" everywhere) and serves the live feeds. To run one
clip directly:

```
uv run python -m edge_node run --camera edge/cameras/cam-err-14-01.yaml --source data/videos/hwy_fixed_cam.mp4 --device NPU
```

Without an NPU use `--device GPU` or `--device CPU`. Where application control blocks the generated
`edge-node.exe`, `python -m edge_node` (as above) does the same.

**Lab drone (Tello EDU).** Once, while connected to the drone's own Wi-Fi, put it on your router:
`uv run python -m edge_node tello-station` (it asks for your router's Wi-Fi name and password). Then
`uv run python -m edge_node tello-find` shows its address, and `serve --drone tello` flies it. Flight
limits are enforced on the edge: 60 seconds a flight, battery floors, a low fixed height, and landing
on a lost video link (`edge/edge_node/drone.py`).

**City drone (DJI Dock, written but not flown).** `serve --drone dji` drives a DJI Dock 2 with a
Matrice 3D through DJI Cloud API (`edge/edge_node/dji_dock.py`): the dock is bound to the platform's
MQTT broker and pushes its video over RTMP to a media server on the edge box (for example MediaMTX,
not included). It is written to DJI's published protocol and tested against a simulated dock
(`edge/tests/test_dji_dock.py`); no DJI hardware has flown it. Run it first with `--dji-simulate`, DJI's
simulated mission, in which the aircraft does not leave the dock.

### 3. Kubernetes (Helm)

The same image runs on Kubernetes ([`deploy/helm/cognicity/`](deploy/helm/cognicity/)): the API and
console, the worker and the agent runner as Deployments, a setup Job for migrations and the knowledge
base, and Postgres and Mosquitto for a single machine (a managed database and broker elsewhere).
On Docker Desktop's Kubernetes (Settings → Kubernetes):

```
docker build -f deploy/docker/Dockerfile.centre -t cognicity-centre:dev .
kubectl create namespace cognicity
kubectl -n cognicity create secret generic cognicity-gemini --from-env-file=.env   # only GEMINI_API_KEY is read
helm install cognicity deploy/helm/cognicity -n cognicity --wait
```

If Docker Desktop built the cluster with **kind** (the node is `desktop-control-plane`), the node
does not see Docker's images; load them before installing:

```
docker save --platform linux/amd64 -o images.tar cognicity-centre:dev pgvector/pgvector:pg17 eclipse-mosquitto:2
docker cp images.tar desktop-control-plane:/images.tar
docker exec desktop-control-plane ctr -n k8s.io images import --digests /images.tar
docker exec desktop-control-plane rm /images.tar
```

Where `helm` itself cannot run (Windows Application Control blocks the unsigned `helm.exe` on the
development machine), the same Helm runs in a container on the cluster's network:
`docker run --rm --network kind -v "$HOME/.kube/config:/kube/config:ro" -v "$PWD/deploy/helm:/apps:ro" -w /apps alpine/helm:4.3.3 --kubeconfig /kube/config --kube-apiserver https://desktop-control-plane:6443 install cognicity ./cognicity -n cognicity`.

The console is then at <http://localhost:8080> and the broker at `mqtt://localhost:1884` (other ports
than the compose stack, so both can run). The worker and agents have liveness probes on a heartbeat
(`centre/cognicity/health.py`); the API has `/healthz` and `/readyz`. Tested on Docker Desktop's
Kubernetes 1.36 (kind, one node): install, the brief's example, `helm upgrade`, and a database outage
drill (`tools/evidence/k8s_outage.sh`); results in [`docs/evidence/kubernetes/`](docs/evidence/kubernetes/).

## Tests

```
docker compose run --rm test                                      # centre + contracts, against the compose Postgres
uv run --package edge-node --with pytest pytest edge/tests        # edge
uv run python experiments/retrieval/eval.py                       # retrieval: 12 configurations, 46 labelled questions
```

[CI](.github/workflows/ci.yml) runs lint, the centre tests on a fresh Postgres with pgvector, the edge
tests, the centre image build and the Helm chart on every push.

## Configuration and sample input

| File | What it configures |
|---|---|
| `.env` (from [`.env.example`](.env.example)) | Gemini key and models, database and broker URLs, approval timeout, correlation radius and window |
| [`data/geo/riyadh.json`](data/geo/riyadh.json) | The city model: locations, cameras, sensors, response stations, the drone and its replay clips |
| [`edge/cameras/*.yaml`](edge/cameras/) | One profile per camera: location, road zone, enabled rules and their thresholds |
| [`data/scenarios/*.yaml`](data/scenarios/) | Timed events from every source, and the duty officer's scripted answers |
| [`data/sample_inputs/`](data/sample_inputs/README.md) | An index of the sample input: scenarios, clips, city model, camera profiles, policy documents |
| [`data/videos/`](data/videos/SOURCES.md) | The six clips, with their sources and licences |
| [`knowledge_base/`](knowledge_base/) | The five policy documents the agents cite (200 numbered clauses) |

## Main dependencies

| Layer | What | Why |
|---|---|---|
| Edge | OpenVINO 2026.5, YOLO11s (Ultralytics, export and training only), ByteTrack (`trackers`, `supervision`), OpenCV | Inference on the NPU at camera frame rate; tracking and readable rules instead of a second model |
| Messaging | MQTT 5 (Mosquitto 2, `paho-mqtt` 2.2) | QoS 1, shared subscriptions; an on-disk outbox on the edge until the centre confirms each event is stored |
| Centre | Python 3.12, FastAPI 0.168, LangGraph 1.3 with its Postgres checkpointer, `google-genai` 3.9 | The four-agent graph, pausing for the officer (`interrupt()`) and resuming after a restart |
| Data | PostgreSQL 17 with pgvector, `psycopg` 3.3 | One store for events, incidents, jobs, clauses and vectors, checkpoints and the audit trace |
| Retrieval | `gemini-embedding-2`; BM25 in SQL; MiniLM-L6 cross-encoder on OpenVINO | Clause-level search that still works without the embedding service |
| Console | React 18, TypeScript, Vite 6, MapLibre GL 4 | Map, incidents, the approval card, the trace and the operator assistant |
| Deployment | Docker Compose; Helm (chart v2, tested with Helm 4.3) on Kubernetes | One image, a role per command |

Every model, with what it was measured to do and its limits: [`docs/models.md`](docs/models.md).
Every design choice, with the options considered: [`docs/decisions/`](docs/decisions/README.md).

## Assumptions

- **Simulated city, real software.** Locations are in Riyadh, but cameras are recorded clips, and 911
  calls, citizen reports and sensor readings come from scenario files. They enter through the same
  ingest path a live integration would use (MQTT, or the API).
- **The policy documents were written for this proposal**, from public emergency-management practice.
  A city replaces them with its own procedures; ingestion and citations do not change.
- **Source reliabilities and evidence weights are documented assumptions**
  (`centre/cognicity/agents/confidence.py`; KB-02 §12 sets the confidence bands) until the city's
  incident history can fit them.
- **Language models are called over Gemini's API.** A sovereign deployment keeps data in the country
  with a local model server behind the same interface (decision 010), and re-runs the evaluation.
- **One edge box per junction**; on the demo laptop, one machine is both the edge and the centre.
- **The Tello EDU is a lab unit, not the city's drone.** It flies indoors at about 1.2 m to show the
  workflow. It has been launched from the console for real: live video, take-off, and an automatic
  landing when it refused a command (`docs/evidence/live_flight/`). The full observation flights
  in the evidence still use recorded clips. In the city the bridge drives a docked drone of an approved type (for example a DJI
  Matrice 3D in a DJI Dock 2), registered with GACA and flown under its operating permit, with any
  approvals other agencies require. Only the driver changes (`Driver` in `edge/edge_node/drone.py`).
  The DJI driver flies to a point 50 m short of the scene at 60 m, checks wind and rain at the dock,
  stays inside the permitted radius and returns home (KB-03 §11.1–11.5). **It has not flown**: it is
  tested only against a simulated dock.
- **The duty officer's answers are scripted** in the scenario files; in the console a person decides.
- **Arabic texts** come from fixed templates (`centre/cognicity/agents/text.py`); a city's
  communications team would review them before use.
- Times in messages and reports are Riyadh local time, 24-hour (UTC+3, KB-04 §2.4).

## Repository

```
edge/            edge node: pipeline, rules, outbox, drone bridge, live feeds      (Python, OpenVINO)
centre/          operations centre: ingest worker, agents, policy RAG, API          (Python, LangGraph)
contracts/       the CityEvent schema shared by edge and centre                     (Pydantic)
dashboard/       the duty officer's console                                         (React, MapLibre)
knowledge_base/  five policy documents
data/            city model, scenarios, sample inputs, video clips
deploy/          Dockerfile, Mosquitto config, Helm chart
experiments/     detector fine-tuning and the retrieval evaluation
docs/            submission, evidence, decisions, model cards, diagrams, build notes
tools/           diagram and document builders, evidence capture
```

The development log ([`docs/DEVLOG.md`](docs/DEVLOG.md)) records what was built each day, what was
measured and the faults found by running it.
