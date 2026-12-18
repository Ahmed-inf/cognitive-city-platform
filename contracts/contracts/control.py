"""Control messages between the operations centre and the edge: drone missions and video jobs.

Events (CityEvent) flow edge -> centre. These flow both ways:

  centre -> edge   city/drone/<drone_id>/commands      DroneCommand  (verify, land)
  edge -> centre   city/drone/<drone_id>/status        DroneStatus   (retained: last known state)
  centre -> edge   city/edge/<site>/jobs               EdgeJob       (process an uploaded video)
  edge -> centre   city/edge/jobs/<job_id>/status      JobStatus

The drone's findings are not here: they are ordinary `drone_verification` CityEvents, so they
join the incident through the same ingest, correlation and agents as every other source.
"""

from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

DroneState = Literal[
    "idle",  # on the ground, ready
    "requested",  # centre side only: mission created, the bridge has not answered yet
    "connecting",
    "taking_off",
    "en_route",  # outdoor units: flying from the dock to the observation point
    "on_scene",  # hovering and streaming; the verdict is formed here
    "landing",
    "landed",  # mission finished normally
    "aborted",  # landed early: operator, battery, video link, refused take-off
    "failed",  # could not fly at all (no drone, no link)
    "offline",
]
FINAL_DRONE_STATES = {"landed", "aborted", "failed"}

JobState = Literal["queued", "running", "done", "failed"]


def _now() -> datetime:
    return datetime.now(UTC)


class DroneCommand(BaseModel):
    cmd: Literal["verify", "land"]
    mission_id: str | None = None  # required for verify
    incident_id: str | None = None
    lat: float | None = None
    lon: float | None = None
    location_id: str | None = None
    location_name: str | None = None
    requested_by: str | None = None  # the operator who confirmed the flight (KB-03 10.4)
    max_flight_s: float = Field(default=60.0, le=120.0)  # KB-03 11.4: indoor unit lands after 60 s
    sent_at: datetime = Field(default_factory=_now)


class DroneStatus(BaseModel):
    drone_id: str
    state: DroneState
    mission_id: str | None = None
    mode: Literal["live", "replay"] = "live"  # replay = recorded clip, never shown as live video
    aircraft: str | None = None  # what is flying, for the console: "Tello EDU", "DJI Matrice 3D"
    battery: int | None = None
    height_cm: int | None = None
    flight_s: float | None = None
    feed_url: str | None = None  # MJPEG of the annotated feed, on the edge box
    message: str | None = None
    verdict_event_id: str | None = None
    at: datetime = Field(default_factory=_now)


class EdgeJob(BaseModel):
    job_id: str
    kind: Literal["video"] = "video"
    camera_id: str  # which camera profile (location, zones, rules) the clip stands for
    path: str  # relative to the shared media root
    media_url: str | None = None  # where to download it if the edge does not share the media root
    requested_by: str | None = None


class JobStatus(BaseModel):
    job_id: str
    state: JobState
    progress: float = Field(default=0.0, ge=0.0, le=1.0)
    feed_url: str | None = None
    clip_uri: str | None = None  # annotated video, relative to the media root
    summary: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None
    at: datetime = Field(default_factory=_now)


def drone_command_topic(drone_id: str) -> str:
    return f"city/drone/{drone_id}/commands"


def drone_status_topic(drone_id: str) -> str:
    return f"city/drone/{drone_id}/status"


def edge_jobs_topic(site: str) -> str:
    return f"city/edge/{site}/jobs"


def job_status_topic(job_id: str) -> str:
    return f"city/edge/jobs/{job_id}/status"
