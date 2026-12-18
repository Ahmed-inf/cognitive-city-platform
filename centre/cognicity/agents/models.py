"""Typed data that flows between the agents.

LLM outputs (ReportExtraction, VisualCheck, Findings, PlanOutput, CoordinationOutput) are
small and flat on purpose: every field is something code checks or shows. Graph state
stores these as plain dicts (JSON), so checkpoints stay portable across versions.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

IncidentType = Literal[
    "multi_vehicle_collision",
    "single_vehicle_collision",
    "vehicle_fire",
    "pedestrian_struck",
    "pedestrian_on_road",
    "road_obstruction",
    "traffic_congestion",
    "hazardous_smoke",
    "dust_storm",
    "false_alarm",
    "unknown",
]
Severity = Literal["Low", "Medium", "High", "Critical"]
SEVERITY_ORDER: list[str] = ["Low", "Medium", "High", "Critical"]
Responder = Literal[
    "red_crescent",
    "civil_defense",
    "traffic_police",
    "traffic_management",
    "coc_duty_officer",
    "district_coordinator",
    "emergency_director",
    "environment_authority",
    "drone_unit",
    "public_information",
]
ActionKind = Literal[
    "dispatch", "notify", "escalation", "diversion", "public_advisory", "drone_verification", "other"
]


# --- Perception -----------------------------------------------------------------------------


class Observation(BaseModel):
    """What one event tells us, in one shape for every source type."""

    event_id: str
    source_type: str
    source_id: str
    method: Literal["rule", "llm_text", "llm_vision"]
    summary: str
    claimed_type: IncidentType | None = None
    vehicles: int | None = None
    casualties_suspected: bool | None = None
    casualties_count: int | None = None
    fire_or_smoke: bool | None = None
    persons_trapped: bool | None = None
    people_on_road: bool | None = None
    lanes_blocked: int | None = None
    reading: str | None = None  # sensor value vs threshold, e.g. "smoke_obscuration 6.1 %/m (alert 4)"
    vlm_reason: str | None = None  # why the keyframes were sent to the vision model
    uncertain: bool = False


class ReportExtraction(BaseModel):
    """Gemini reads a 911 call or citizen report."""

    claimed_type: IncidentType
    vehicles: int | None = Field(None, description="number of vehicles mentioned, if any")
    casualties_suspected: bool = Field(description="injured, unconscious or not-moving people mentioned")
    casualties_count: int | None = None
    fire_or_smoke: bool
    persons_trapped: bool
    people_on_road: bool
    location_text: str = ""
    summary: str = Field(description="one factual sentence, no speculation")


class VisualCheck(BaseModel):
    """Gemini looks at the keyframes of an ambiguous camera or drone event."""

    incident_visible: bool
    incident_type: IncidentType
    vehicles_involved: int
    stopped_vehicles: int
    collision_visible: bool
    fire_or_smoke: bool
    people_on_road: bool
    lanes_blocked: int
    visible_evidence: list[str] = Field(description="short phrases describing only what is visible")
    uncertain: bool
    summary: str


# --- Investigation --------------------------------------------------------------------------


class EvidenceLink(BaseModel):
    event_id: str
    relation: Literal["direct", "consistent", "conflicting"] = Field(
        description="direct: the source itself reports the incident; consistent: a different kind of signal the "
        "hypothesis explains, as a cause or an effect; conflicting: contradicts the hypothesis at the same place "
        "and time (a different event type is not a conflict)"
    )
    why: str


class RelatedIncident(BaseModel):
    incident_id: str = Field(description="an incident id returned by nearby_events")
    link: Literal["cause", "consequence", "same_cause"] = Field(
        description="cause: it led to this incident; consequence: this incident led to it (e.g. a secondary "
        "collision in this incident's queue); same_cause: both come from one underlying event"
    )
    why: str


class ToolEvidence(BaseModel):
    source: str = Field(
        description="sensor or camera id exactly as sensor_history or traffic_flow returned it"
    )
    relation: Literal["consistent", "not_observed"] = Field(
        description="consistent: its readings fit the hypothesis; not_observed: at this place and time it should "
        "show the incident's effects and does not (clean air beside a reported fire, traffic flowing past a "
        "reported crash)"
    )
    why: str


class Findings(BaseModel):
    hypothesis: IncidentType
    alternative: IncidentType | None = None
    evidence: list[EvidenceLink]
    tool_evidence: list[ToolEvidence] = []
    casualties_suspected: bool
    casualties_count: int | None = None
    fire_or_smoke: bool
    persons_trapped: bool
    lanes_blocked: int | None = None
    open_questions: list[str] = []
    related: list[RelatedIncident] = []
    summary: str


# --- Planning -------------------------------------------------------------------------------


class Action(BaseModel):
    action: str = Field(description="imperative, specific, e.g. 'Dispatch EMS to Intersection A northbound'")
    kind: ActionKind
    responder: Responder
    priority: Literal["immediate", "high", "normal"]
    citations: list[str] = Field(
        description="chunk ids of the policy passages that require or permit this action"
    )


class PlanOutput(BaseModel):
    incident_type: IncidentType
    severity: Severity
    severity_reason: str
    summary: str
    actions: list[Action]


# --- Coordination ---------------------------------------------------------------------------


class Message(BaseModel):
    responder: Responder
    when: Literal["now", "after_approval"] = Field(description="as listed: send now, or draft for approval")
    message_en: str = Field(description="at most 600 characters")
    message_ar: str = Field(description="Arabic, at most 600 characters")


class CoordinationOutput(BaseModel):
    messages: list[Message]
    public_advisory_en: str | None = None
    public_advisory_ar: str | None = None
    vms_ar: list[str] = Field(default_factory=list, description="up to 3 lines, 18 characters each")
    vms_en: list[str] = Field(default_factory=list, description="up to 3 lines, 18 characters each")


class ApprovalDecision(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    decision: Literal["approve", "edit", "reject", "timeout"]
    officer: str = Field(min_length=1, max_length=80)  # KB-05 §8.1: a named person decides
    note: str = Field(default="", max_length=1000)
    severity: Severity | None = None  # an officer may change severity, including down (KB-05 §4.4)
    actions: list[int] | None = None  # indices of the gated actions approved; None = all of them
    flight: dict | None = None  # set by the system, never the client: did the approved flight launch
