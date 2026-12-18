"""City policy as code: the parts that must never depend on a language model.

- severity_floor:   the minimum severity from the KB-02 matrix (the LLM may raise, never lower)
- mandatory:        responders that KB-01 section 4, KB-02 section 2 and KB-03 section 4 require
- gating:           which actions wait for the duty officer (KB-02 5.1, KB-03 10.5, KB-05 section 4)
- check_plan:       validates the Planning agent's output before anyone sees it (KB-05 section 6)

Every rule returns the clause it implements, so the report can say why.
"""

from dataclasses import dataclass, field

from cognicity.agents.models import SEVERITY_ORDER, Action

COLLISIONS = {"multi_vehicle_collision", "single_vehicle_collision"}
HIGH_BY_DEFAULT = {"multi_vehicle_collision", "vehicle_fire", "pedestrian_struck"}
LIFE_SAFETY = {"red_crescent", "civil_defense", "traffic_police"}
# "reclassification" is added by code only, never by a model: a proposed downgrade (KB-05 §4.4)
GATED_KINDS = {"escalation", "diversion", "public_advisory", "drone_verification", "reclassification"}
DIVERSION_TYPES = COLLISIONS | {"vehicle_fire", "road_obstruction", "pedestrian_struck"}


def sev_at_least(a: str, b: str) -> bool:
    return SEVERITY_ORDER.index(a) >= SEVERITY_ORDER.index(b)


def sev_max(a: str, b: str) -> str:
    return a if sev_at_least(a, b) else b


@dataclass
class Signals:
    """Facts the rules need. Readings come from sensor events directly, not from the LLM."""

    incident_type: str
    vehicles: int | None = None  # vehicles involved, from direct evidence (not queue counts)
    casualties_suspected: bool = False
    casualties_count: int | None = None
    fire_or_smoke: bool = False
    persons_trapped: bool = False
    lanes_blocked: int | None = None
    co_ppm: float | None = None
    pm10: float | None = None
    smoke_or_co_alert: bool = False  # a roadside sensor crossed its smoke or CO alert threshold
    drone_verified: bool = False  # a drone verdict is already part of the incident


def severity_floor(s: Signals) -> tuple[str, list[str]]:
    """Minimum severity under KB-02 section 10, and the clauses that set it."""
    crit = []
    if s.casualties_suspected and s.fire_or_smoke:
        crit.append("KB-02 §10.1: suspected casualties with fire or smoke")
    if s.co_ppm is not None and s.co_ppm >= 200:
        crit.append(f"KB-02 §10.1: carbon monoxide {s.co_ppm:g} ppm (≥ 200)")
    if s.casualties_count is not None and s.casualties_count >= 5:
        crit.append(f"KB-02 §10.1: {s.casualties_count} casualties (mass casualty)")
    if s.persons_trapped and s.fire_or_smoke:
        crit.append("KB-02 §10.1: persons trapped with fire or smoke")
    if crit:
        return "Critical", crit

    high = []
    if s.incident_type in HIGH_BY_DEFAULT:
        high.append(f"KB-02 §10.2: {s.incident_type.replace('_', ' ')} is High by default")
    if s.incident_type in COLLISIONS:
        if s.fire_or_smoke:
            high.append("KB-02 §10.2: collision with fire or smoke")
        if s.casualties_suspected:
            high.append("KB-02 §10.2: collision with suspected casualties")
        if (s.lanes_blocked or 0) >= 2:
            high.append(f"KB-02 §10.2: collision with {s.lanes_blocked} lanes blocked")
    if s.incident_type == "dust_storm" and (s.pm10 or 0) >= 600:
        high.append(f"KB-02 §10.2: PM10 {s.pm10:g} µg/m³ (≥ 600)")
    if high:
        return "High", high

    med = []
    if s.incident_type == "single_vehicle_collision":
        med.append("KB-02 §10.3: single-vehicle collision")
    if s.incident_type == "road_obstruction":
        med.append("KB-02 §10.3: road obstruction")
    if s.incident_type == "hazardous_smoke" or (s.smoke_or_co_alert and s.incident_type == "unknown"):
        med.append("KB-02 §10.3: smoke above the alert threshold")
    if s.incident_type == "dust_storm" and 300 <= (s.pm10 or 0) < 600:
        med.append(f"KB-02 §10.3: PM10 {s.pm10:g} µg/m³ (300 to 600)")
    if s.incident_type == "traffic_congestion" and (s.lanes_blocked or 0) >= 1:
        med.append("KB-02 §10.3: non-recurring congestion with a lane blocked")
    if s.incident_type == "pedestrian_on_road":
        med.append("KB-02 §10.3: pedestrian on the carriageway")
    if med:
        return "Medium", med
    return "Low", ["KB-02 §10.4: no higher criterion applies"]


def mandatory(s: Signals, severity: str) -> dict[str, str]:
    """Responder -> the clause that requires it."""
    req: dict[str, str] = {}
    t = s.incident_type
    if t == "multi_vehicle_collision":
        for r in ("red_crescent", "traffic_police", "traffic_management"):
            req[r] = "KB-01 §4.1"
    if t == "single_vehicle_collision":
        req["traffic_police"] = "KB-01 §4.2"
        if s.casualties_suspected:
            req["red_crescent"] = "KB-01 §4.2"
    if t in COLLISIONS and s.fire_or_smoke:
        req["civil_defense"] = "KB-01 §4.3"
    if t == "vehicle_fire":
        for r in ("civil_defense", "red_crescent", "traffic_police", "traffic_management"):
            req[r] = "KB-01 §4.4"
    if t in ("pedestrian_struck", "pedestrian_on_road"):
        for r in ("red_crescent", "traffic_police"):
            req[r] = "KB-01 §4.5"
    if t == "road_obstruction":
        for r in ("traffic_police", "traffic_management"):
            req[r] = "KB-01 §4.6"
    if t == "traffic_congestion":
        req["traffic_management"] = "KB-01 §4.7"
    if t == "hazardous_smoke" or s.smoke_or_co_alert:
        req.setdefault("civil_defense", "KB-03 §4.1")
        req.setdefault("environment_authority", "KB-03 §4.1")
    if t == "dust_storm":
        req["environment_authority"] = "KB-03 §4.3"
        req["traffic_management"] = "KB-03 §4.3"
    if t == "false_alarm":
        return {}
    if sev_at_least(severity, "High"):
        req["coc_duty_officer"] = "KB-02 §2.2"
    elif severity == "Medium":
        req["district_coordinator"] = "KB-02 §2.3"
    if severity == "Critical":
        req["emergency_director"] = "KB-02 §2.4"
    return req


def hold_downgrade(plan: dict, standing: dict) -> dict:
    """KB-05 §4.4 and KB-02 §13.1: a re-analysis may propose a lower severity but never apply it.
    The incident keeps its standing type and severity (precautionary principle, KB-05 §5.2) and
    the proposal becomes a decision for the duty officer. With no answer it stays as it is: only
    the escalation broadcast proceeds on timeout (KB-02 §5.3)."""
    proposed = {"incident_type": plan["incident_type"], "severity": plan["severity"]}
    action = {
        "action": (
            f"Confirm reclassification from {standing['incident_type'].replace('_', ' ')} ({standing['severity']}) "
            f"to {proposed['incident_type'].replace('_', ' ')} ({proposed['severity']}): {plan.get('severity_reason') or plan['summary']}"
        )[:400],
        "kind": "reclassification",
        "responder": "coc_duty_officer",
        "priority": "high",
        "citations": ["KB-05 §4.4", "KB-02 §13.1"],
    }
    return {
        **plan,
        "incident_type": standing["incident_type"],
        "severity": standing["severity"],
        "proposed": proposed,
        "actions": [*plan["actions"], action],
    }


def is_downgrade(proposed: str, standing: str | None) -> bool:
    return bool(standing) and not sev_at_least(proposed, standing)


def is_gated(a: Action | dict) -> bool:
    """Actions reserved for a human (KB-05 section 4): escalation broadcasts, diversions and
    closures, public advisories, drone launches. Life-saving dispatch is never gated (KB-02 5.1)."""
    kind = a["kind"] if isinstance(a, dict) else a.kind
    return kind in GATED_KINDS


def is_life_safety(a: Action | dict) -> bool:
    kind = a["kind"] if isinstance(a, dict) else a.kind
    responder = a["responder"] if isinstance(a, dict) else a.responder
    return responder in LIFE_SAFETY and kind in ("dispatch", "notify")


@dataclass
class CheckResult:
    ok: bool
    issues: list[str] = field(default_factory=list)
    severity: str = "Low"
    severity_floor: str = "Low"
    raised_by_rule: bool = False

    def as_dict(self) -> dict:
        return self.__dict__.copy()


def check_plan(plan: dict, signals: Signals, floor: str, allowed_citations: set[str]) -> CheckResult:
    """KB-05 section 6.1: complete, cited from retrieved passages, mandatory responders present."""
    issues: list[str] = []
    severity = plan["severity"]
    raised = False
    if not sev_at_least(severity, floor):
        severity, raised = floor, True  # KB-05 5.1: never below the rule-based minimum

    actions = plan.get("actions", [])
    if not actions and plan["incident_type"] != "false_alarm":
        issues.append("The plan has no actions.")
    for i, a in enumerate(actions, start=1):
        if not a.get("citations"):
            issues.append(f"Action {i} ('{a['action'][:60]}') cites no policy passage.")
        bad = [c for c in a.get("citations", []) if c not in allowed_citations]
        if bad:
            issues.append(
                f"Action {i} cites passages that were not retrieved: {', '.join(bad)}. Cite only listed ids."
            )

    present = {a["responder"] for a in actions}
    for r, clause in mandatory(signals, severity).items():
        if r not in present:
            issues.append(f"Missing mandatory responder '{r}' ({clause}).")

    t = plan["incident_type"]
    if sev_at_least(severity, "High") and not any(a["kind"] == "escalation" for a in actions):
        level = "Level 3 (KB-02 §3.4)" if severity == "Critical" else "Level 2 (KB-02 §3.3)"
        issues.append(
            f"{severity} severity requires the {level} escalation: add an action of kind 'escalation'."
        )
    if (
        t in DIVERSION_TYPES
        and sev_at_least(severity, "High")
        and not any(a["kind"] == "diversion" for a in actions)
    ):
        issues.append("KB-01 §10.2 requires a diversion plan for this incident type at High or above.")
    # KB-03 11.1: no outdoor flight in dust at or above 600 µg/m³ PM10 (visibility below 1 km)
    no_fly = (signals.pm10 or 0) >= 600
    wants_drone = any(a["kind"] == "drone_verification" for a in actions)
    if no_fly and wants_drone:
        issues.append(
            f"KB-03 §11.1: no outdoor drone flight while PM10 is {signals.pm10:g} µg/m³ (≥ 600): "
            "remove the 'drone_verification' action."
        )
    elif (
        sev_at_least(severity, "Medium")
        and not no_fly
        and not signals.drone_verified
        and t != "false_alarm"
        and not wants_drone
    ):
        issues.append("KB-03 §10.1: recommend aerial drone verification (kind 'drone_verification').")
    return CheckResult(
        ok=not issues, issues=issues, severity=severity, severity_floor=floor, raised_by_rule=raised
    )
