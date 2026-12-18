"""The incident workflow: a LangGraph state graph with four agents and code checkpoints.

    perception -> investigation -> retrieve -> planning -> policy_check --(fails, max 2 retries)--> planning
                                                                       \\-> dispatch -> request_approval
    request_approval --(gated actions)--> await_approval (interrupt) -> coordination -> report
                     \\----------------(none)-----------------------> coordination -> report

Agents (LLM): Perception (reads reports, checks ambiguous keyframes), Investigation (tool loop),
Planning (policy-grounded actions), Coordination (bilingual messages).
Code: correlation (before the graph), confidence, severity minimum, mandatory responders,
plan validation, life-safety dispatch, approval gating, the report.

ADK equivalents: the graph is a custom orchestrator; perception ~ ParallelAgent of LlmAgents;
investigation ~ LlmAgent with FunctionTools; planning + policy_check ~ LoopAgent(max_iterations=3)
with a checker; await_approval ~ a long-running tool that pauses for a person.
"""

import logging
import operator
from collections import Counter
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from cognicity.agents import confidence as conf
from cognicity.agents import policy, prompts, text
from cognicity.agents.models import (
    ApprovalDecision,
    CoordinationOutput,
    Findings,
    Observation,
    PlanOutput,
    ReportExtraction,
    VisualCheck,
)
from cognicity.agents.report import build_report
from cognicity.llm import LLMCall, LLMError

log = logging.getLogger("centre.agents")


class State(TypedDict, total=False):
    incident_id: str
    run: int
    incident: dict
    events: list[dict]
    city: dict  # map context for this location: diversions, facilities, weather
    observations: list[dict]
    sensor: dict
    findings: dict
    tool_log: list[dict]
    signals: dict
    floor: dict
    confidence: dict
    passages: list[dict]
    plan: dict
    check: dict
    attempts: int
    manual_review: bool
    action_status: dict  # str(action index) -> status
    approval: dict
    coordination: dict
    report: dict
    degraded: Annotated[list[str], operator.add]
    messages: Annotated[list[dict], operator.add]


@dataclass
class Deps:
    """Everything the nodes touch outside the state. Tests pass fakes."""

    llm: Any
    trace: Callable[[str, int, str, str, dict], None]
    update_incident: Callable[..., bool]
    retrieve: Callable[[list[str]], tuple[list[dict], bool]]
    get_chunks: Callable[[list[str]], list[dict]]
    tools_for: Callable[[float, float, datetime, set[str], str], Any]
    declarations: list
    prior_observations: Callable[[str], dict[str, dict]]
    prior_dispatches: Callable[[str, int], set[str]]
    run_stats: Callable[[str, int], dict]
    media_root: Path
    approval_timeout_s: float = 180.0
    # (kind, responder) -> highest severity at which a person approved it in an earlier run
    prior_approvals: Callable[[str, int], dict[tuple[str, str], str]] = lambda iid, run: {}
    # agencies that were sent a message in an earlier run -> the first run that alerted them
    prior_recipients: Callable[[str, int], dict[str, int]] = lambda iid, run: {}


def _now() -> str:
    return datetime.now(UTC).isoformat()


# --- perception helpers --------------------------------------------------------------------

SMOKE_METRICS = {"smoke_obscuration", "co_ppm"}
DUST_METRICS = {"pm10", "pm25"}


def vlm_reason(ev: dict, media_root: Path) -> str | None:
    """Why this event's keyframes go to the vision model, or None. Complete detection patterns
    (e.g. two vehicles stopped in contact after a sudden stop) are trusted as they are."""
    if ev["source_type"] not in ("camera", "drone"):
        return None
    frames = (ev.get("media") or {}).get("keyframes") or []
    if not frames or not all((media_root / f).is_file() for f in frames):
        return None
    if ev["event_type"] == "drone_verification":
        return "drone footage is checked before it confirms or contradicts an incident (KB-03)"
    if ev["event_type"] in ("stopped_vehicle", "person_down", "collision_suspected") and not (
        ev.get("payload") or {}
    ).get("pattern_complete", False):
        return f"{ev['event_type']} without the full detection pattern (pattern_complete is false)"
    return None


READING_TOOLS = {"sensor_history": ("sensor", "sensor"), "traffic_flow": ("camera", "camera")}


def checked_readings(claimed: list[dict], tool_log: list[dict], obs: list[dict]) -> list[dict]:
    """Keep a looked-up reading only if a tool really returned that sensor or camera, and only if
    the source is not already counted as an event of this incident (no source counts twice)."""
    returned = {
        x[key]: source_type
        for t in tool_log
        if t["tool"] in READING_TOOLS and isinstance(t["result"], list)
        for source_type, key in [READING_TOOLS[t["tool"]]]
        for x in t["result"]
        if isinstance(x, dict) and x.get(key)
    }
    counted = {o["source_id"] for o in obs}
    out, seen = [], set()
    for r in claimed:
        if r["source"] in returned and r["source"] not in counted | seen:
            out.append({**r, "source_type": returned[r["source"]]})
            seen.add(r["source"])
    return out


VIDEO_CHECK = {("drone", "rule"), ("drone", "llm_vision"), ("camera", "llm_vision")}


def false_alarm_needs_video(f: dict, obs: list[dict]) -> dict:
    """KB-02 §10.4: an alarm is false only when video verification disproves it. Until a drone (or
    a camera image) has looked, the reported type stands at whatever confidence the evidence gives
    (KB-02 §12.3: low confidence does not lower severity) and verification is requested. The
    evidence labels are turned round with the hypothesis: what supported "false alarm" now
    counts against the reported type."""
    if f["hypothesis"] != "false_alarm" or any((o["source_type"], o["method"]) in VIDEO_CHECK for o in obs):
        return f
    claimed = [o["claimed_type"] for o in obs if o.get("claimed_type") not in (None, "false_alarm")]
    reported = f.get("alternative") if f.get("alternative") not in (None, "false_alarm") else None
    reported = reported or (Counter(claimed).most_common(1)[0][0] if claimed else None)
    if reported is None:
        return f
    by_id = {o["event_id"]: o for o in obs}
    evidence = [
        {
            **e,
            "relation": ("direct" if by_id[e["event_id"]].get("claimed_type") == reported else "consistent")
            if e["relation"] == "conflicting"
            else "conflicting",
        }
        for e in f["evidence"]
    ]
    readings = [
        {**r, "relation": "not_observed" if r["relation"] == "consistent" else "consistent"}
        for r in f.get("tool_evidence", [])
    ]
    note = f"Not closed as a false alarm: that needs video verification (KB-02 §10.4); kept as {reported}, unverified."
    return {
        **f,
        "hypothesis": reported,
        "alternative": "false_alarm",
        "evidence": evidence,
        "tool_evidence": readings,
        "summary": f"{f['summary']} {note}",
        "kept_by_rule": "KB-02 §10.4",
    }


def rule_observation(ev: dict) -> Observation:
    p, et = ev.get("payload") or {}, ev["event_type"]
    o = Observation(
        event_id=ev["event_id"],
        source_type=ev["source_type"],
        source_id=ev["source_id"],
        method="rule",
        summary=ev.get("description") or et,
    )
    partial = not p.get("pattern_complete", False)
    if et == "collision_suspected":
        v = p.get("vehicles")  # the edge sends the vehicle classes; other producers a count
        n = (len(v) if isinstance(v, list) else v if isinstance(v, int) else 0) or None
        o.claimed_type = "multi_vehicle_collision" if (n or 2) >= 2 else "single_vehicle_collision"
        o.vehicles = n
    elif et == "stopped_vehicle":
        o.claimed_type, o.lanes_blocked, o.uncertain = "road_obstruction", 1, partial
    elif et == "congestion":
        o.claimed_type, o.vehicles = "traffic_congestion", p.get("vehicles_on_road")
    elif et == "pedestrian_on_road":
        o.claimed_type, o.people_on_road = "pedestrian_on_road", True
    elif et == "person_down":
        o.claimed_type, o.casualties_suspected, o.people_on_road, o.uncertain = (
            "pedestrian_struck",
            True,
            True,
            partial,
        )
    elif et == "drone_verification":
        o.vehicles = p.get("vehicles")
    elif et == "sensor_threshold":
        metric = p.get("metric", "")
        o.reading = f"{metric} {p.get('value')} {p.get('unit', '')} (alert {p.get('threshold')})".replace(
            "  ", " "
        )
        o.claimed_type = (
            "hazardous_smoke" if metric in SMOKE_METRICS else "dust_storm" if metric in DUST_METRICS else None
        )
        o.fire_or_smoke = metric in SMOKE_METRICS or None
        o.uncertain = p.get("consecutive_over", 2) < 2  # KB-03 §2.2: a single spike is not reliable
    return o


KEYWORDS = {
    "collision": ("crash", "collision", "collided", "accident", "hit", "حادث", "تصادم", "اصطدام"),
    "fire": ("fire", "smoke", "burning", "flames", "دخان", "حريق", "نار"),
    "injured": ("injur", "hurt", "bleeding", "unconscious", "not moving", "مصاب", "إصاب", "نزيف"),
    "trapped": ("trapped", "stuck inside", "محتجز", "عالق"),
    "several": (
        "two cars",
        "2 cars",
        "three",
        "several",
        "multiple",
        "cars",
        "vehicles",
        "سيارتين",
        "سيارات",
    ),
}


def keyword_observation(ev: dict) -> Observation:
    """KB-05 §7.1 degraded mode: read a report with keywords when the model is unavailable."""
    t = (ev.get("description") or "").lower()
    has = {k: any(w in t for w in ws) for k, ws in KEYWORDS.items()}
    claimed = (
        ("multi_vehicle_collision" if has["several"] else "single_vehicle_collision")
        if has["collision"]
        else "vehicle_fire"
        if has["fire"]
        else "unknown"
    )
    return Observation(
        event_id=ev["event_id"],
        source_type=ev["source_type"],
        source_id=ev["source_id"],
        method="rule",
        summary=(ev.get("description") or "")[:200],
        claimed_type=claimed,
        casualties_suspected=has["injured"],
        fire_or_smoke=has["fire"],
        persons_trapped=has["trapped"],
        uncertain=True,
    )


def sensor_summary(events: list[dict]) -> dict:
    peak: dict[str, float] = {}
    smoke: list[float] | None = None  # [value, alert threshold] of the strongest smoke alarm
    alert, readings = False, []
    for ev in events:
        if ev["event_type"] != "sensor_threshold":
            continue
        p = ev.get("payload") or {}
        m, v = p.get("metric"), p.get("value")
        if m and v is not None:
            peak[m] = max(peak.get(m, v), v)
        if m == "smoke_obscuration" and v is not None and (smoke is None or v > smoke[0]):
            smoke = [v, p.get("threshold", 4.0)]
        if m in SMOKE_METRICS and p.get("consecutive_over", 2) >= 2:
            alert = True
        readings.append(
            f"{ev['source_id']} {m} {v} {p.get('unit', '')} (alert {p.get('threshold')}, "
            f"{p.get('consecutive_over', '?')} consecutive readings over)"
        )
    return {
        "co_ppm": peak.get("co_ppm"),
        "pm10": peak.get("pm10"),
        "smoke": smoke,
        "smoke_or_co_alert": alert,
        "readings": readings,
    }


# --- investigation helpers -----------------------------------------------------------------

PRECEDENCE = [
    "vehicle_fire",
    "pedestrian_struck",
    "multi_vehicle_collision",
    "single_vehicle_collision",
    "road_obstruction",
    "pedestrian_on_road",
    "hazardous_smoke",
    "dust_storm",
    "traffic_congestion",
]


def rule_findings(obs: list[dict]) -> dict:
    """KB-05 §7.1: classify from the detection rules when the model is unavailable."""
    claimed = [o["claimed_type"] for o in obs if o.get("claimed_type")]
    hyp = next((t for t in PRECEDENCE if t in claimed), "unknown")
    lanes = [o["lanes_blocked"] for o in obs if o.get("lanes_blocked")]
    return Findings(
        hypothesis=hyp,
        evidence=[
            {
                "event_id": o["event_id"],
                "relation": "direct" if o.get("claimed_type") == hyp else "consistent",
                "why": "rule-based grouping (language model unavailable)",
            }
            for o in obs
        ],
        casualties_suspected=any(o.get("casualties_suspected") for o in obs),
        fire_or_smoke=any(o.get("fire_or_smoke") for o in obs),
        persons_trapped=any(o.get("persons_trapped") for o in obs),
        lanes_blocked=max(lanes) if lanes else None,
        summary="Classified from detection rules; language model unavailable.",
    ).model_dump()


def signals_from(f: dict, obs: list[dict], sensor: dict) -> policy.Signals:
    """Facts for the rules. Precautionary (KB-02 §8.2): a fact stated by any non-conflicting source
    counts, even if the Investigation agent left it out."""
    conflicting = {e["event_id"] for e in f["evidence"] if e["relation"] == "conflicting"}
    support = [o for o in obs if o["event_id"] not in conflicting]

    def any_(k: str) -> bool:
        return any(o.get(k) for o in support)

    direct = {e["event_id"] for e in f["evidence"] if e["relation"] == "direct"}
    # vehicles involved: from sources that report the incident itself (a queue count is not a crash count)
    vehicles = [o["vehicles"] for o in support if o["event_id"] in direct and o.get("vehicles")]
    counts = [o["casualties_count"] for o in support if o.get("casualties_count")]
    lanes = [o["lanes_blocked"] for o in support if o.get("lanes_blocked")]
    if f.get("casualties_count"):
        counts.append(f["casualties_count"])
    if f.get("lanes_blocked"):
        lanes.append(f["lanes_blocked"])
    return policy.Signals(
        incident_type=f["hypothesis"],
        vehicles=max(vehicles) if vehicles else None,
        casualties_suspected=f["casualties_suspected"] or any_("casualties_suspected"),
        casualties_count=max(counts) if counts else None,
        # KB-03 §4.2: smoke near a road with traffic impact is handled as a collision with fire or smoke
        fire_or_smoke=f["fire_or_smoke"] or any_("fire_or_smoke") or sensor["smoke_or_co_alert"],
        persons_trapped=f["persons_trapped"] or any_("persons_trapped"),
        lanes_blocked=max(lanes) if lanes else None,
        co_ppm=sensor["co_ppm"],
        pm10=sensor["pm10"],
        smoke_or_co_alert=sensor["smoke_or_co_alert"],
        drone_verified=any(o["source_type"] == "drone" for o in support),
    )


def clause_of(reason: str) -> str:
    return reason.split(":")[0].strip()


# --- planning helpers ----------------------------------------------------------------------


def rule_actions(
    actions: list[dict], sig: policy.Signals, severity: str, city: dict, location_name: str
) -> list[dict]:
    """The actions the rules require that `actions` lacks, each citing its clause. Used when the
    model is unavailable (template plan) and after the last failed regeneration (KB-05 §6.2)."""
    present = {a["responder"] for a in actions}
    kinds = {a["kind"] for a in actions}
    out = []
    for r, clause in policy.mandatory(sig, severity).items():
        if r not in present:
            life = r in policy.LIFE_SAFETY
            out.append(
                {
                    "action": f"{'Dispatch' if life else 'Notify'} {text.responder_en(r)} to {location_name}",
                    "kind": "dispatch" if life else "notify",
                    "responder": r,
                    "priority": "immediate" if life else "high",
                    "citations": [clause],
                    "added_by": "policy",
                }
            )
    if policy.sev_at_least(severity, "High") and "escalation" not in kinds:
        critical = severity == "Critical"
        out.append(
            {
                "action": "Escalate to Level 3: request national resources"
                if critical
                else "Escalate to Level 2: activate the multi-agency coordination cell",
                "kind": "escalation",
                "responder": "coc_duty_officer",
                "priority": "high",
                "citations": ["KB-02 §3.4" if critical else "KB-02 §3.3", "KB-02 §5.1"],
                "added_by": "policy",
            }
        )
    if (
        sig.incident_type in policy.DIVERSION_TYPES
        and policy.sev_at_least(severity, "High")
        and "diversion" not in kinds
    ):
        route = (city.get("diversions") or ["the pre-approved diversion for this location"])[0]
        out.append(
            {
                "action": f"Activate diversion: {route}",
                "kind": "diversion",
                "responder": "traffic_management",
                "priority": "high",
                "citations": ["KB-01 §10.2"],
                "added_by": "policy",
            }
        )
    if (
        policy.sev_at_least(severity, "Medium")
        and not sig.drone_verified
        and sig.incident_type != "false_alarm"
        and (sig.pm10 or 0) < 600  # KB-03 11.1: no outdoor flight in heavy dust
        and "drone_verification" not in kinds
    ):
        out.append(
            {
                "action": f"Aerial verification over {location_name}, observe-only",
                "kind": "drone_verification",
                "responder": "drone_unit",
                "priority": "normal",
                "citations": ["KB-03 §10.1"],
                "added_by": "policy",
            }
        )
    return out


def template_plan(state: dict) -> dict:
    """KB-05 §7.1: the rules' own plan when the model is unavailable."""
    floor, inc = state["floor"]["severity"], state["incident"]
    sig = policy.Signals(**state["signals"])
    return {
        "incident_type": state["findings"]["hypothesis"],
        "severity": floor,
        "severity_reason": "; ".join(state["floor"]["reasons"]),
        "summary": state["findings"]["summary"],
        "actions": rule_actions([], sig, floor, state["city"], inc["location_name"]),
        "template": True,
    }


def add_missing(plan: dict, sig: policy.Signals, severity: str, city: dict, location_name: str) -> dict:
    """After the last failed regeneration (KB-05 §6.2): add what the rules require, so nothing
    mandatory is lost, and let a person review the rest."""
    actions = list(plan["actions"])
    return {
        **plan,
        "severity": severity,
        "actions": actions + rule_actions(actions, sig, severity, city, location_name),
    }


def _fit_vms(lines: list[str]) -> tuple[list[str], bool]:
    """KB-04 §6.1: at most 3 lines of 18 characters."""
    fixed = [ln.strip()[:18] for ln in lines[:3] if ln.strip()]
    return fixed, fixed != [ln.strip() for ln in lines if ln.strip()]


# --- the graph -----------------------------------------------------------------------------


def build_graph(d: Deps, checkpointer=None):
    def recorder(state: State, node: str) -> Callable[[LLMCall], None]:
        return lambda call: d.trace(state["incident_id"], state["run"], node, "llm_call", call.as_dict())

    def perception(state: State) -> dict:
        iid, run = state["incident_id"], state["run"]
        rec = recorder(state, "perception")
        prior = d.prior_observations(iid)
        todo = [ev for ev in state["events"] if ev["event_id"] not in prior]

        def observe(ev: dict) -> tuple[Observation, str | None]:
            if ev["event_type"] in ("dispatch_call", "citizen_report"):
                try:
                    r = d.llm.structured(
                        purpose="perception:report",
                        system=prompts.REPORT,
                        prompt=prompts.report_prompt(ev),
                        schema=ReportExtraction,
                        record=rec,
                    )
                except LLMError as e:
                    return keyword_observation(ev), f"perception: {ev['event_id']} read by keywords ({e})"
                return Observation(
                    event_id=ev["event_id"],
                    source_type=ev["source_type"],
                    source_id=ev["source_id"],
                    method="llm_text",
                    summary=r.summary,
                    claimed_type=r.claimed_type,
                    vehicles=r.vehicles,
                    casualties_suspected=r.casualties_suspected,
                    casualties_count=r.casualties_count,
                    fire_or_smoke=r.fire_or_smoke,
                    persons_trapped=r.persons_trapped,
                    people_on_road=r.people_on_road,
                ), None
            base = rule_observation(ev)
            reason = vlm_reason(ev, d.media_root)
            if not reason:
                return base, None
            try:
                v = d.llm.structured(
                    purpose="perception:vision",
                    system=prompts.VISION,
                    prompt=prompts.vision_prompt(ev, reason),
                    schema=VisualCheck,
                    images=[d.media_root / f for f in ev["media"]["keyframes"]],
                    record=rec,
                )
            except LLMError as e:
                return base.model_copy(
                    update={"uncertain": True, "vlm_reason": reason}
                ), f"perception: vision ({e})"
            return base.model_copy(
                update={
                    "method": "llm_vision",
                    "summary": v.summary,
                    "claimed_type": v.incident_type if v.incident_visible else "false_alarm",
                    "vehicles": v.vehicles_involved or None,
                    "fire_or_smoke": v.fire_or_smoke,
                    "people_on_road": v.people_on_road,
                    "lanes_blocked": v.lanes_blocked or None,
                    "uncertain": v.uncertain,
                    "vlm_reason": reason,
                }
            ), None

        degraded: list[str] = []
        new: dict[str, dict] = {}
        with ThreadPoolExecutor(max_workers=4) as pool:  # independent sources are read in parallel
            for ev, (o, deg) in zip(todo, pool.map(observe, todo), strict=True):
                new[ev["event_id"]] = o.model_dump()
                d.trace(iid, run, "perception", "observation", new[ev["event_id"]])
                if deg:
                    degraded.append(deg)
        obs = [new.get(ev["event_id"]) or prior[ev["event_id"]] for ev in state["events"]]
        return {"observations": obs, "sensor": sensor_summary(state["events"]), "degraded": degraded}

    def investigation(state: State) -> dict:
        iid, run, inc, obs = state["incident_id"], state["run"], state["incident"], state["observations"]
        ref = datetime.fromisoformat(state["events"][0]["timestamp"])
        tools = d.tools_for(inc["lat"], inc["lon"], ref, {e["event_id"] for e in state["events"]}, iid)
        degraded: list[str] = []
        try:
            f, tool_log = d.llm.tool_loop(
                purpose="investigation",
                system=prompts.INVESTIGATION,
                prompt=prompts.investigation_prompt(inc, obs, ref),
                tools=tools.functions(),
                declarations=d.declarations,
                schema=Findings,
                max_steps=4,
                record=recorder(state, "investigation"),
            )
            f = f.model_dump()
        except LLMError as e:
            f, tool_log = rule_findings(obs), []
            degraded.append(f"investigation: rule-based ({e})")
        for t in tool_log:
            d.trace(iid, run, "investigation", "tool_call", t)
        known = {o["event_id"] for o in obs}
        f["evidence"] = [e for e in f["evidence"] if e["event_id"] in known]
        # like citations: a link must name an incident the tool actually returned
        seen = {
            x.get("incident_id")
            for t in tool_log
            if t["tool"] == "nearby_events" and isinstance(t["result"], dict)
            for x in t["result"].get("other_incidents", []) + t["result"].get("events", [])
        }
        f["related"] = [r for r in f.get("related", []) if r["incident_id"] in seen - {None, iid}]
        f["tool_evidence"] = checked_readings(f.get("tool_evidence", []), tool_log, obs)
        f = false_alarm_needs_video(f, obs)
        if f.get("kept_by_rule"):
            d.trace(iid, run, "investigation", "rule", {"rule": "KB-02 §10.4", "kept_as": f["hypothesis"]})
        sig = signals_from(f, obs, state["sensor"])
        floor, reasons = policy.severity_floor(sig)
        return {
            "findings": f,
            "tool_log": tool_log,
            "signals": asdict(sig),
            "floor": {"severity": floor, "reasons": reasons},
            "confidence": conf.fuse(f["evidence"], {o["event_id"]: o for o in obs}, f["tool_evidence"]),
            "degraded": degraded,
        }

    def retrieve(state: State) -> dict:
        sig, floor = state["signals"], state["floor"]
        queries = prompts.retrieval_queries(
            state["findings"]["hypothesis"], sig, floor["severity"], bool(state["findings"].get("related"))
        )
        passages, degraded = d.retrieve(queries)
        # the clauses the rules implement are always citable, whether or not search ranked them
        required = [clause_of(r) for r in floor["reasons"]]
        required += list(policy.mandatory(policy.Signals(**sig), floor["severity"]).values())
        required += ["KB-02 §5.1", "KB-05 §5.1"]
        if policy.sev_at_least(floor["severity"], "High"):
            required.append("KB-02 §3.4" if floor["severity"] == "Critical" else "KB-02 §3.3")
        if floor["severity"] != "Low":
            required.append("KB-03 §10.1")
        if state["findings"]["hypothesis"] in policy.DIVERSION_TYPES:
            required.append("KB-01 §10.2")
        have = {p["chunk_id"] for p in passages}
        passages = passages + d.get_chunks([c for c in dict.fromkeys(required) if c not in have])
        d.trace(
            state["incident_id"],
            state["run"],
            "retrieve",
            "retrieval",
            {
                "queries": queries,
                "chunks": [[p["chunk_id"], p["matched_by"], p.get("reranked", False)] for p in passages],
                "full_text_only": degraded,
            },
        )
        return {
            "passages": passages,
            "degraded": ["retrieval: BM25 + reranker only (embeddings unavailable)"] if degraded else [],
        }

    def planning(state: State) -> dict:
        attempts = state.get("attempts", 0) + 1
        sig = policy.Signals(**state["signals"])
        mandatory = policy.mandatory(sig, state["floor"]["severity"])
        try:
            plan = d.llm.structured(
                purpose=f"planning#{attempts}",
                system=prompts.PLANNING,
                prompt=prompts.planning_prompt(state, mandatory, state["city"]),
                schema=PlanOutput,
                record=recorder(state, "planning"),
            ).model_dump()
            degraded: list[str] = []
        except LLMError as e:
            plan = template_plan(state)
            degraded = [f"planning: rule template ({e})"]
        return {"plan": plan, "attempts": attempts, "degraded": degraded}

    def policy_check(state: State) -> dict:
        sig = policy.Signals(**state["signals"])
        allowed = {p["chunk_id"] for p in state["passages"]}
        plan = state["plan"]
        if sig.drone_verified:  # the footage already supports the incident: no second flight
            plan = {**plan, "actions": [a for a in plan["actions"] if a["kind"] != "drone_verification"]}
        res = policy.check_plan(plan, sig, state["floor"]["severity"], allowed)
        plan = {**plan, "severity": res.severity}
        check = {**res.as_dict(), "attempt": state["attempts"], "next": "dispatch"}
        standing = state["incident"]
        if (
            res.ok
            and policy.is_downgrade(res.severity, standing.get("severity"))
            and standing.get("incident_type")
        ):
            plan = policy.hold_downgrade(plan, standing)  # KB-05 §4.4: proposed, not applied
            check = {**check, "held": {"standing": standing["severity"], "proposed": res.severity}}
            return {"plan": plan, "check": check}
        if res.ok:
            return {"plan": plan, "check": check}
        if state["attempts"] < 3 and not plan.get("template"):  # KB-05 §6.2: at most two regenerations
            return {"check": {**check, "next": "planning"}}
        plan = add_missing(plan, sig, res.severity, state["city"], state["incident"]["location_name"])
        return {"plan": plan, "check": check, "manual_review": True}

    def dispatch(state: State) -> dict:
        """KB-02 §5.1, KB-04 §3.4: life-saving dispatch goes now, never held for approval.
        One alert per agency (KB-04 §3.3), from a fixed bilingual template (no model in this path)."""
        iid, run, plan, sig = state["incident_id"], state["run"], state["plan"], state["signals"]
        already = d.prior_dispatches(iid, run)
        life = [(i, a) for i, a in enumerate(plan["actions"]) if policy.is_life_safety(a)]
        agencies = list(dict.fromkeys(a["responder"] for _, a in life))
        facts_en, facts_ar = _facts(state)
        approach = state["city"]["weather"].get("approach_from") if sig["fire_or_smoke"] else None
        status, msgs = dict(state.get("action_status") or {}), []
        for responder in agencies:
            idx = [i for i, a in life if a["responder"] == responder]
            if responder in already:
                status.update({str(i): "sent_earlier" for i in idx})
                continue
            en, ar = text.alert(
                incident_id=iid,
                incident_type=plan["incident_type"],
                severity=plan["severity"],
                band=state["confidence"]["band"],
                location=_location(state),
                facts_en=facts_en,
                facts_ar=facts_ar,
                approach=approach,
                others=[r for r in agencies if r != responder],
                responder=responder,
            )
            m = _message(responder, "dispatch", "immediate", ar, en, idx)
            msgs.append(m)
            status.update({str(i): "sent" for i in idx})
            d.trace(iid, run, "dispatch", "message", m)
        return {"messages": msgs, "action_status": status}

    def coordination(state: State) -> dict:
        """KB-05 §3.5: notifications go now; escalation notices, other gated messages, the public
        advisory and VMS are drafted, and the duty officer approves the text itself."""
        iid, run, plan = state["incident_id"], state["run"], state["plan"]
        status = dict(state.get("action_status") or {})
        groups = _groups(plan)
        if not groups:
            return {"coordination": {"drafts": [], "issues": []}}
        advisory = any(a["kind"] in ("diversion", "public_advisory") for a in plan["actions"])
        vms = any(a["kind"] == "diversion" for a in plan["actions"])
        written, degraded = _write(d, state, groups, advisory, vms, recorder(state, "coordination"))
        msgs, drafts = [], []
        for g in groups:
            ar, en = written["messages"][(g["responder"], g["when"])]
            if g["when"] == "now":
                m = _message(g["responder"], "notification", "automatic", ar, en, g["indices"])
                msgs.append(m)
                status.update({str(i): "sent" for i in g["indices"]})
                d.trace(iid, run, "coordination", "message", m)
            else:
                drafts.append(
                    _message(g["responder"], _channel(plan, g), "after_approval", ar, en, g["indices"])
                )
                status.update({str(i): "drafted" for i in g["indices"]})
        coord = {
            "drafts": drafts,
            "advisory": written["advisory"],
            "vms": written["vms"],
            "issues": written["issues"],
        }
        return {"coordination": coord, "messages": msgs, "action_status": status, "degraded": degraded}

    def request_approval(state: State) -> dict:
        """A re-analysis does not ask again for what a person already approved: the same kind of
        action for the same agency, at the same or a lower severity. Anything new, or a higher
        severity (Level 2 -> Level 3 escalation), goes back to the duty officer."""
        iid, run, plan, coord = state["incident_id"], state["run"], state["plan"], state["coordination"]
        earlier = d.prior_approvals(iid, run)
        status = dict(state.get("action_status") or {})
        gated = []
        for i, a in enumerate(plan["actions"]):
            if not policy.is_gated(a):
                continue
            was = earlier.get((a["kind"], a["responder"]))
            if was and a["kind"] != "reclassification" and policy.sev_at_least(was, plan["severity"]):
                status[str(i)] = "approved_earlier"
            else:
                gated.append({"index": i, **a})
        if not gated:
            return {"approval": {"decision": "not_required"}, "action_status": status}
        asked = {g["index"] for g in gated}
        drafts = [dft for dft in coord["drafts"] if asked & set(dft["action_index"])]
        req = {
            "incident_id": iid,
            "run": run,
            "incident_type": plan["incident_type"],
            "severity": plan["severity"],
            "confidence": state["confidence"]["percent"],
            "band": state["confidence"]["band"],
            "summary": plan["summary"],
            "actions": gated,
            "drafts": drafts,  # the officer approves the exact text that will be sent
            "advisory": coord.get("advisory"),
            "vms": coord.get("vms"),
            "requested_at": _now(),
            "timeout_s": d.approval_timeout_s,
            "on_timeout": "the escalation broadcast proceeds (KB-02 §5.3); diversions, advisories and drone "
            "launch wait for a person (KB-05 §4)",
        }
        # the officer sees the assessment, evidence and sources behind what they are asked to approve
        draft = {**build_report({**state, "action_status": status}, d.run_stats(iid, run)), "draft": True}
        d.update_incident(
            iid,
            run,
            status="awaiting_approval",
            approval=req,
            report=draft,
            approval_requested_at=datetime.now(UTC),
            incident_type=plan["incident_type"],
            severity=plan["severity"],
            confidence=state["confidence"]["score"],
        )
        return {"approval": {"decision": "pending", "request": req}, "action_status": status}

    def await_approval(state: State) -> dict:
        req = state["approval"]["request"]
        decision = ApprovalDecision.model_validate(interrupt(req))  # pauses; resumed with Command(resume=...)
        plan = dict(state["plan"])
        status = dict(state.get("action_status") or {})
        gated = [a["index"] for a in req["actions"]]
        chosen = set(decision.actions) if decision.actions is not None else set(gated)
        for i in gated:
            kind = plan["actions"][i]["kind"]
            if decision.decision in ("approve", "edit"):
                status[str(i)] = "approved" if i in chosen else "rejected"
            elif decision.decision == "reject":
                status[str(i)] = "rejected"
            else:  # timeout: KB-02 §5.3 releases the escalation only; KB-05 §4 keeps the rest for a person
                status[str(i)] = "approved_on_timeout" if kind == "escalation" else "awaiting_human"
        for i in gated:  # an approved reclassification applies the proposal (KB-05 §4.4)
            if plan["actions"][i]["kind"] == "reclassification" and status[str(i)] == "approved":
                plan["reclassified_from"] = {k: plan[k] for k in ("incident_type", "severity")}
                plan.update(plan["proposed"])
                plan["severity_set_by_officer"] = plan["proposed"]["severity"]
        if decision.decision == "edit" and decision.severity and decision.severity != plan["severity"]:
            plan["severity_set_by_officer"] = decision.severity  # KB-05 §4.4: a person may also lower it
            plan["severity"] = decision.severity
        d.trace(state["incident_id"], state["run"], "await_approval", "decision", decision.model_dump())
        return {
            "plan": plan,
            "action_status": status,
            "approval": {**decision.model_dump(), "request": req, "decided_at": _now()},
            "manual_review": state.get("manual_review", False) or decision.decision == "timeout",
        }

    def release(state: State) -> dict:
        """Send what was approved, as drafted (KB-04 §4.2). Drafts are rewritten only when they no
        longer match: the officer changed severity, or approved part of an agency's actions."""
        iid, run, plan = state["incident_id"], state["run"], state["plan"]
        status, coord = dict(state["action_status"]), dict(state["coordination"])
        ok = ("approved", "approved_on_timeout")
        ready, rewrite = [], []
        for dft in coord["drafts"]:
            approved = [i for i in dft["action_index"] if status.get(str(i)) in ok]
            if not approved:
                continue
            if plan.get("severity_set_by_officer") or len(approved) < len(dft["action_index"]):
                rewrite.append({**_group_of(plan, dft["recipient"], approved)})
            else:
                ready.append(dft)
        degraded: list[str] = []
        if rewrite:
            written, degraded = _write(d, state, rewrite, False, False, recorder(state, "release"))
            for g in rewrite:
                ar, en = written["messages"][(g["responder"], "after_approval")]
                ready.append(
                    _message(g["responder"], _channel(plan, g), "after_approval", ar, en, g["indices"])
                )
        msgs = []
        for m in ready:
            timed_out = any(status.get(str(i)) == "approved_on_timeout" for i in m["action_index"])
            m = {**m, "mode": "on_timeout" if timed_out else "after_approval", "sent_at": _now()}
            msgs.append(m)
            status.update(
                {str(i): "sent_on_timeout" if timed_out else "sent_after_approval" for i in m["action_index"]}
            )
            d.trace(iid, run, "release", "message", m)
        msgs += stand_downs(state, status)
        flight = state["approval"].get("flight") or {}
        if flight.get("error"):  # approved, but the drone could not fly (busy, offline): say so
            for i, a in enumerate(plan["actions"]):
                if a["kind"] == "drone_verification" and status.get(str(i)) == "sent_after_approval":
                    status[str(i)] = "not_flown"
        # KB-04 §5.3: the advisory and VMS go out only with an approved diversion (or an approved advisory)
        granted = [
            {"kind": a["kind"], "responder": a["responder"], "severity": plan["severity"]}
            for i, a in enumerate(plan["actions"])
            if status.get(str(i)) in ("sent_after_approval", "sent_on_timeout", "approved")
        ]
        if granted:
            d.trace(iid, run, "release", "approved", {"actions": granted})
        kinds = {
            plan["actions"][int(i)]["kind"]
            for i, st in status.items()
            if st in ("sent_after_approval", "sent_on_timeout")
        }
        coord["advisory_published"] = bool(coord.get("advisory")) and bool(
            kinds & {"diversion", "public_advisory"}
        )
        coord["vms_published"] = bool(coord.get("vms")) and "diversion" in kinds
        return {"messages": msgs, "action_status": status, "coordination": coord, "degraded": degraded}

    def stand_downs(state: State, status: dict) -> list[dict]:
        """KB-04 §8.1, KB-02 §7.2: once the duty officer confirms a reclassification, every agency
        alerted earlier that the new plan no longer needs is stood down, from a fixed template."""
        iid, run, plan = state["incident_id"], state["run"], state["plan"]
        confirmed = [
            i
            for i, a in enumerate(plan["actions"])
            if a["kind"] == "reclassification" and status.get(str(i)) == "approved"
        ]
        if not confirmed or not plan.get("reclassified_from"):
            return []
        needed = {a["responder"] for a in plan["actions"] if a["kind"] != "reclassification"}
        alerted = d.prior_recipients(iid, run)
        at = prompts.local(state["approval"].get("decided_at") or _now())
        out = []
        for responder in sorted(alerted, key=lambda r: (alerted[r], r)):
            if responder in needed or responder == "coc_duty_officer":  # the officer made the decision
                continue
            en, ar = text.stand_down(
                incident_id=iid, was=plan["reclassified_from"], now=plan, at=at, responder=responder
            )
            m = {**_message(responder, "stand_down", "after_approval", ar, en, confirmed), "sent_at": _now()}
            out.append(m)
            d.trace(iid, run, "release", "message", m)
        return out

    def report(state: State) -> dict:
        rep = build_report(state, d.run_stats(state["incident_id"], state["run"]))
        d.update_incident(
            state["incident_id"],
            state["run"],
            status="active",
            incident_type=rep["incident_type"],
            severity=rep["severity"],
            confidence=state["confidence"]["score"],
            manual_review=rep["manual_review"],
            report=rep,
            approval=None,
        )
        return {"report": rep}

    def after_check(state: State) -> str:
        return state["check"]["next"]

    def after_request(state: State) -> str:
        return "await_approval" if state["approval"]["decision"] == "pending" else "report"

    nodes = {
        "perception": perception,
        "investigation": investigation,
        "retrieve": retrieve,
        "planning": planning,
        "policy_check": policy_check,
        "dispatch": dispatch,
        "coordination": coordination,
        "request_approval": request_approval,
        "await_approval": await_approval,
        "release": release,
        "report": report,
    }
    g = StateGraph(State)
    for name, fn in nodes.items():
        g.add_node(name, _traced(name, fn, d))
    g.add_edge(START, "perception")
    g.add_edge("perception", "investigation")
    g.add_edge("investigation", "retrieve")
    g.add_edge("retrieve", "planning")
    g.add_edge("planning", "policy_check")
    g.add_conditional_edges("policy_check", after_check, ["planning", "dispatch"])
    g.add_edge("dispatch", "coordination")
    g.add_edge("coordination", "request_approval")
    g.add_conditional_edges("request_approval", after_request, ["await_approval", "report"])
    g.add_edge("await_approval", "release")
    g.add_edge("release", "report")
    g.add_edge("report", END)
    return g.compile(checkpointer=checkpointer)


def _traced(name: str, fn: Callable[[State], dict], d: Deps) -> Callable[[State], dict]:
    """KB-05 §8.1: each workflow step is recorded with its output and duration."""

    def node(state: State) -> dict:
        t0 = datetime.now(UTC)
        out = fn(state)  # an interrupt propagates from here; it is recorded when the decision arrives
        ms = int((datetime.now(UTC) - t0).total_seconds() * 1000)
        d.trace(state["incident_id"], state["run"], name, "node_output", {"ms": ms, "output": _brief(out)})
        log.info("%s run %s: %s done in %d ms", state["incident_id"], state["run"], name, ms)
        return out

    return node


def _brief(out: dict) -> dict:
    """Node output for the trace, without bulky passage text (retrieval is traced separately)."""
    b = dict(out)
    if "passages" in b:
        b["passages"] = [p["chunk_id"] for p in b["passages"]]
    return b


# --- coordination helpers ------------------------------------------------------------------


def _location(state: dict) -> dict:
    inc = state["incident"]
    return {
        "name": inc["location_name"],
        "name_ar": state["city"].get("location_name_ar"),
        "lat": inc["lat"],
        "lon": inc["lon"],
    }


def _facts(state: dict) -> tuple[list[str], list[str]]:
    sig, sensor = state["signals"], state["sensor"]
    return text.facts(
        vehicles=sig.get("vehicles"),
        fire_or_smoke=sig["fire_or_smoke"],
        casualties=sig["casualties_suspected"],
        trapped=sig["persons_trapped"],
        smoke=tuple(sensor["smoke"]) if sensor.get("smoke") else None,
        co_ppm=sensor.get("co_ppm"),
    )


def _message(recipient: str, channel: str, mode: str, ar: str, en: str, indices: list[int]) -> dict:
    """KB-04 §9.1: recipient, channel, time, both languages, immediate or after approval."""
    return {
        "recipient": recipient,
        "channel": channel,
        "mode": mode,
        "sent_at": _now() if mode != "after_approval" else None,
        "message_ar": ar[:600],
        "message_en": en[:600],
        "action_index": indices,
    }


def _groups(plan: dict) -> list[dict]:
    """Non-life-safety actions grouped per agency and timing: one message each (KB-04 §3.3)."""
    out: dict[tuple[str, str], dict] = {}
    for i, a in enumerate(plan["actions"]):
        if policy.is_life_safety(a) or a["kind"] == "reclassification":  # a decision, not a message
            continue
        when = "after_approval" if policy.is_gated(a) else "now"
        g = out.setdefault(
            (a["responder"], when), {"responder": a["responder"], "when": when, "indices": [], "actions": []}
        )
        g["indices"].append(i)
        g["actions"].append(f"{a['action']} [{a['kind']}]")
    return list(out.values())


def _group_of(plan: dict, responder: str, indices: list[int]) -> dict:
    return {
        "responder": responder,
        "when": "after_approval",
        "indices": indices,
        "actions": [f"{plan['actions'][i]['action']} [{plan['actions'][i]['kind']}]" for i in indices],
    }


def _channel(plan: dict, g: dict) -> str:
    kinds = {plan["actions"][i]["kind"] for i in g["indices"]}
    return "escalation broadcast" if "escalation" in kinds else "notification"


def _write(
    d: Deps, state: dict, groups: list[dict], advisory: bool, vms: bool, rec
) -> tuple[dict, list[str]]:
    """Coordination agent call, with the template as the fallback (KB-05 §7.1). Code then enforces
    what the standard makes checkable: one message per agency, 600 characters, VMS 3 x 18."""
    plan = state["plan"]
    agencies = list(dict.fromkeys(a["responder"] for a in plan["actions"] if policy.is_life_safety(a)))
    issues: list[str] = []
    degraded: list[str] = []
    try:
        out = d.llm.structured(
            purpose="coordination",
            system=prompts.COORDINATION,
            prompt=prompts.coordination_prompt(state, groups, agencies, advisory, vms, _facts(state)[0]),
            schema=CoordinationOutput,
            record=rec,
        ).model_dump()
    except LLMError as e:
        out = {"messages": []}
        degraded.append(f"coordination: template messages ({e})")
    by_key = {(m["responder"], m["when"]): m for m in out.get("messages", [])}
    messages = {}
    for g in groups:
        m = by_key.get((g["responder"], g["when"]))
        if m is None:
            if not degraded:
                issues.append(f"no message written for {g['responder']} ({g['when']}); template used")
            en, ar = _template_message(state, g, agencies)
        else:
            en, ar = m["message_en"], m["message_ar"]
            if len(en) > 600 or len(ar) > 600:
                issues.append(f"message to {g['responder']} cut to 600 characters (KB-04 §3.2)")
        messages[(g["responder"], g["when"])] = (ar, en)
    adv = None
    if advisory:
        if out.get("public_advisory_en") and out.get("public_advisory_ar"):
            adv = {"ar": out["public_advisory_ar"], "en": out["public_advisory_en"]}
        else:
            adv = _template_advisory(state)
    signs = None
    if vms:
        ar_lines, cut_ar = _fit_vms(out.get("vms_ar") or [])
        en_lines, cut_en = _fit_vms(out.get("vms_en") or [])
        if not ar_lines or not en_lines:
            if not degraded:
                issues.append("no VMS text written; standard sign text used")
            ar_lines, en_lines = (
                ["حادث أمامك", "توقع تأخيرًا", "اتبع التحويلة"],
                ["INCIDENT AHEAD", "EXPECT DELAYS", "FOLLOW DIVERSION"],
            )
        elif cut_ar or cut_en:
            issues.append("VMS text cut to 3 lines of 18 characters (KB-04 §6.1)")
        signs = {"ar": ar_lines, "en": en_lines}
    return {
        "messages": messages,
        "advisory": adv,
        "vms": signs,
        "issues": issues,
    }, degraded


def _template_message(state: dict, g: dict, agencies: list[str]) -> tuple[str, str]:
    plan, iid = state["plan"], state["incident_id"]
    loc = _location(state)
    facts_en, facts_ar = _facts(state)
    what = "; ".join(a.rsplit(" [", 1)[0] for a in g["actions"])
    en = (
        f"{iid} | {text.type_en(plan['incident_type'])} | {plan['severity'].upper()}, confidence "
        f"{state['confidence']['band']} | {loc['name']} | {', '.join(facts_en) or 'details pending'} | "
        f"Also responding: {', '.join(text.responder_en(a) for a in agencies) or 'none'} | Requested: {what}"
    )
    ar = (
        f"{iid} | {text.TYPE.get(plan['incident_type'], ('', ''))[1]} | الخطورة: "
        f"{text.SEVERITY.get(plan['severity'], '')} | {loc['name_ar'] or loc['name']} | "
        f"{'، '.join(facts_ar) or 'التفاصيل قيد التحديث'} | المطلوب: {what}"
    )
    return en[:600], ar[:600]


def _template_advisory(state: dict) -> dict:
    loc = _location(state)
    route = (state["city"].get("diversions") or [None])[0]
    en = f"{loc['name']}: traffic is disrupted." + (f" {route}." if route else "") + " Expect delays."
    ar = f"{loc['name_ar'] or loc['name']}: تعطل في حركة المرور. يرجى اتباع التحويلات وتوقع تأخيرًا."
    return {"ar": ar, "en": en}
