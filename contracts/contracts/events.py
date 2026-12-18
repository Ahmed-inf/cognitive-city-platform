"""CityEvent: the single message format between every source and the operations centre.

Producers: the edge node (fixed cameras, uploaded videos, the drone feed), the drone
bridge, the sensor simulator, the 911/CAD feed and the citizen-report app.

Transport:
  MQTT topic  city/events/<source_type>/<source_id>   (edge, drone, sensors)
  HTTP        POST /api/events                         (911/CAD, citizen app)

Both carry the same JSON, so the centre has one validation path.
"""

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field

SCHEMA_VERSION = "1"

SourceType = Literal["camera", "drone", "sensor", "dispatch", "citizen"]


class EventType(StrEnum):
    # edge vision rules (cameras, uploads, drone feed)
    STOPPED_VEHICLE = "stopped_vehicle"
    COLLISION_SUSPECTED = "collision_suspected"
    CONGESTION = "congestion"
    PEDESTRIAN_ON_ROAD = "pedestrian_on_road"
    PERSON_DOWN = "person_down"
    # physical AI
    DRONE_VERIFICATION = "drone_verification"
    # environmental sensors
    SENSOR_THRESHOLD = "sensor_threshold"
    # people
    DISPATCH_CALL = "dispatch_call"
    CITIZEN_REPORT = "citizen_report"
    # context only (stored, queryable by agents, never opens an incident)
    TRAFFIC_FLOW = "traffic_flow"
    SENSOR_READING = "sensor_reading"
    HEARTBEAT = "heartbeat"


CONTEXT_EVENT_TYPES = {EventType.TRAFFIC_FLOW, EventType.SENSOR_READING, EventType.HEARTBEAT}


class GeoPoint(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class MediaRef(BaseModel):
    """Pointers to media kept at the edge or in object storage. Video itself never travels on the bus."""

    keyframes: list[str] = Field(default_factory=list, description="Frames around the trigger, oldest first")
    clip_uri: str | None = None
    stream_url: str | None = None
    video_offset_s: float | None = Field(default=None, description="Trigger time inside the source video")


class CityEvent(BaseModel):
    schema_version: str = SCHEMA_VERSION
    event_id: str = Field(default_factory=lambda: f"evt-{uuid4().hex[:12]}")
    source_type: SourceType
    source_id: str = Field(description="Camera, drone, sensor or feed id, e.g. cam-err-14-01")
    event_type: EventType
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    location: GeoPoint
    location_id: str | None = Field(default=None, description="Named place from the geo file, e.g. ERR-14")
    location_name: str | None = None
    confidence: float = Field(default=1.0, ge=0.0, le=1.0, description="Producer's own score for this event")
    description: str | None = Field(default=None, description="Human-readable summary or the caller's words")
    payload: dict[str, Any] = Field(default_factory=dict, description="Source-specific details")
    media: MediaRef | None = None


def is_trigger(event_type: EventType | str) -> bool:
    """Trigger events can open or update an incident. Context events are only stored."""
    return EventType(event_type) not in CONTEXT_EVENT_TYPES


def topic_for(event: CityEvent) -> str:
    return f"city/events/{event.source_type}/{event.source_id}"


def ack_topic(source_id: str) -> str:
    """Where the centre confirms that an event from `source_id` is stored (end-to-end ack)."""
    return f"city/acks/{source_id}"
