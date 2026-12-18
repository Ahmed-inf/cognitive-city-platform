"""HTTP API and the operator dashboard. Stateless, so it scales horizontally behind a load balancer.

Health probes, event ingest for HTTP sources (911/CAD, citizen app), incidents with their
reports and audit trace, the duty officer's approval, the operator chat, drone flights,
video uploads, scenario replays, live updates over WebSocket, the edge media (keyframes,
clips) and the dashboard build.
"""

import asyncio
import logging
import threading
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

import yaml
from fastapi import FastAPI, File, Form, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from cognicity import chat, db, drone, geo, incidents, scenario, uploads
from cognicity.agents.models import ApprovalDecision
from cognicity.agents.report import to_markdown
from cognicity.config import get_settings
from cognicity.live import Hub
from cognicity.llm import LLMError
from contracts import CityEvent

s = get_settings()
logging.basicConfig(level=s.log_level, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("centre.api")
hub = Hub(s.database_url)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    hub.start()
    yield
    await hub.stop()


app = FastAPI(title="Cognitive City operations centre", version="0.3.0", lifespan=lifespan)

Path(s.media_root).mkdir(parents=True, exist_ok=True)
app.mount("/media", StaticFiles(directory=s.media_root), name="media")
SCENARIOS = Path(s.geo_path).resolve().parents[1] / "scenarios"  # data/scenarios next to data/geo


@app.get("/healthz")
def healthz() -> dict:
    """Liveness: the process is up."""
    return {"ok": True}


@app.get("/readyz")
def readyz() -> dict:
    """Readiness: we can reach the database. Kubernetes stops routing traffic here if not."""
    try:
        db.ping(s.database_url)
    except Exception as e:  # any failure means not ready
        raise HTTPException(503, f"database unavailable: {e.__class__.__name__}") from e
    return {"ok": True}


@app.post("/api/events", status_code=202)
def post_event(ev: CityEvent) -> dict:
    """HTTP ingest for sources that are not on the MQTT bus (911/CAD, citizen reports)."""
    stored, incident_id = incidents.ingest_event(ev)
    return {"event_id": ev.event_id, "stored": stored, "incident_id": incident_id}


@app.get("/api/events")
def get_events(limit: int = 50, triggers_only: bool = False) -> list[dict]:
    return db.recent_events(s.database_url, min(limit, 500), triggers_only)


@app.get("/api/alerts")
def get_alerts(limit: int = 40) -> list[dict]:
    """Trigger events with the incident each one joined (archived incidents left out)."""
    return incidents.recent_alerts(min(limit, 200))


@app.get("/api/incidents")
def list_incidents(limit: int = 50) -> list[dict]:
    return incidents.list_incidents(min(limit, 200))


def _incident(incident_id: str) -> dict:
    try:
        return incidents.detail(incident_id)
    except KeyError:
        raise HTTPException(404, f"no incident {incident_id}") from None


@app.get("/api/incidents/{incident_id}")
def get_incident(incident_id: str) -> dict:
    return _incident(incident_id)


@app.get("/api/incidents/{incident_id}/report.md", response_class=PlainTextResponse)
def get_report_markdown(incident_id: str) -> str:
    inc = _incident(incident_id)
    if not inc["report"]:
        raise HTTPException(409, f"{incident_id} has no report yet (status {inc['status']})")
    return to_markdown(inc["report"])


@app.get("/api/incidents/{incident_id}/trace")
def get_trace(incident_id: str, run: int | None = None) -> list[dict]:
    """KB-05 §8.1 audit trail: every step, model call, tool call, retrieval and decision."""
    _incident(incident_id)
    return incidents.get_trace(incident_id, run)


@app.post("/api/incidents/{incident_id}/decision", status_code=202)
def post_decision(incident_id: str, decision: ApprovalDecision) -> dict:
    """The duty officer approves, edits or rejects the gated actions (KB-02 §5.2)."""
    if decision.decision == "timeout":
        raise HTTPException(422, "timeout is recorded by the system, not submitted")
    inc = {**_incident(incident_id), "incident_id": incident_id}
    run, flight = drone.record_decision(inc, decision.model_dump(exclude={"flight"}))  # KB-03 §10.4
    if run is None:
        raise HTTPException(409, f"{incident_id} is not waiting for a decision")
    return {"incident_id": incident_id, "run": run, "queued": True, "flight": flight}


# --- live updates ------------------------------------------------------------------------


@app.websocket("/ws")
async def live(ws: WebSocket) -> None:
    """One socket per browser. Messages are hints ("INC-1005 changed"); the page refetches."""
    await ws.accept()
    q = hub.subscribe()
    try:
        await ws.send_json({"kind": "hello"})
        while True:
            try:
                msg = await asyncio.wait_for(q.get(), timeout=20)
            except TimeoutError:
                msg = {"kind": "ping"}  # keeps proxies and load balancers from closing an idle socket
            await ws.send_json(msg)
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        hub.unsubscribe(q)


# --- city map ------------------------------------------------------------------------------


@app.get("/api/city")
def city_map() -> dict:
    """Locations, cameras, sensors, facilities and the drone, for the dashboard map."""
    c = geo.city()
    return {
        k: c[k]
        for k in ("city", "center", "locations", "cameras", "sensors", "facilities", "drone", "weather")
    }


# --- operator chat -------------------------------------------------------------------------


class ChatRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    question: str = Field(min_length=1, max_length=2000)
    history: list[chat.Turn] = Field(default_factory=list, max_length=20)
    incident_id: str | None = None
    operator: str | None = Field(default=None, max_length=80)


@app.post("/api/chat")
def post_chat(req: ChatRequest) -> dict:
    """Cited answers about procedures and the live picture. Read-only: it never acts."""
    try:
        return chat.answer(req.question, req.history, req.incident_id, req.operator)
    except LLMError as e:
        raise HTTPException(503, f"assistant unavailable: {e}") from e


# --- drone ---------------------------------------------------------------------------------


class DroneRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    incident_id: str
    operator: str = Field(min_length=1, max_length=80)


class LandRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    operator: str = Field(default="operator", max_length=80)


@app.get("/api/drone")
def get_drone() -> dict:
    return drone.overview()


@app.post("/api/drone/missions", status_code=202)
def post_drone_mission(req: DroneRequest) -> dict:
    """The operator confirms a verification flight for an incident (KB-03 10.4)."""
    try:
        return drone.request_mission(req.incident_id, req.operator)
    except drone.DroneError as e:
        raise HTTPException(e.status, str(e)) from e


@app.post("/api/drone/land", status_code=202)
def post_drone_land(req: LandRequest) -> dict:
    """Land now (KB-03 11.4). Always accepted; the bridge puts it ahead of everything else."""
    try:
        return drone.land(req.operator)
    except drone.DroneError as e:
        raise HTTPException(e.status, str(e)) from e


# --- video uploads -------------------------------------------------------------------------


@app.get("/api/uploads/profiles")
def get_upload_profiles() -> list[dict]:
    return uploads.profiles()


@app.get("/api/uploads")
def get_uploads(limit: int = 20) -> list[dict]:
    return uploads.recent(min(limit, 100))


@app.post("/api/uploads", status_code=202)
async def post_upload(
    file: Annotated[UploadFile, File()],
    camera_id: Annotated[str, Form()],
    operator: Annotated[str | None, Form()] = None,
) -> dict:
    """Store the clip and send the edge box a job; progress arrives over /ws."""
    try:
        return await run_in_threadpool(
            uploads.create,
            file.filename or "clip.mp4",
            file.file,
            camera_id.strip(),
            (operator or "").strip()[:80] or None,
        )
    except uploads.UploadError as e:
        raise HTTPException(e.status, str(e)) from e
    finally:
        await file.close()


# --- scenario replays (demo) ---------------------------------------------------------------


class ReplayRequest(BaseModel):
    pace: float = Field(default=0.0, ge=0.0, le=1.0, description="1 = real time between alerts, 0 = at once")


@app.get("/api/scenarios")
def get_scenarios() -> list[dict]:
    return scenario.catalogue(SCENARIOS) if SCENARIOS.is_dir() else []


@app.post("/api/scenarios/{scenario_id}/run", status_code=202)
def run_scenario(scenario_id: str, req: ReplayRequest | None = None) -> dict:
    """Replay a scenario's alerts through the real ingest path. The approval is left to the operator."""
    f = SCENARIOS / f"{scenario_id}.yaml"
    if not scenario_id.replace("_", "").replace("-", "").isalnum() or not f.is_file():
        raise HTTPException(404, f"no scenario {scenario_id}")
    sc = yaml.safe_load(f.read_text(encoding="utf-8"))
    pace = req.pace if req else 0.0

    def go() -> None:
        try:
            ids = scenario.inject(sc, pace)
            log.info("scenario %s replayed -> %s", scenario_id, sorted({i for i in ids if i}))
        except Exception:
            log.exception("scenario %s failed", scenario_id)

    threading.Thread(target=go, name=f"scenario-{scenario_id}", daemon=True).start()
    return {"scenario": scenario_id, "events": len(sc["events"]), "pace": pace}


@app.post("/api/demo/reset")
def demo_reset() -> dict:
    """Demo only: archive open incidents so the next replay starts clean (KB-05 4.5: in
    operation a person closes incidents one by one)."""
    return {"archived": incidents.close_all_open()}


# --- the dashboard (built by `npm run build` in dashboard/, copied into the image) ----------

_dash = Path(s.dashboard_dir)
if (_dash / "index.html").is_file():
    app.mount("/", StaticFiles(directory=_dash, html=True), name="dashboard")
else:
    log.info("no dashboard build at %s; API only (dev: npm run dev in dashboard/)", _dash)
