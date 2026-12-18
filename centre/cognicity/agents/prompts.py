"""System prompts and prompt builders. Kept in one file so they can be reviewed as policy.

Each prompt says what the agent decides and, just as important, what it must leave to
code or to people (severity minimum, mandatory responders, approval).
"""

import json
from datetime import UTC, datetime, timedelta, timezone

from cognicity.agents import text

AST = timezone(timedelta(hours=3), "AST")  # KB-04 §2.4: local time, 24-hour

REPORT = """You read emergency calls and citizen reports for the Riyadh City Operations Centre.
Extract only what the text states; do not guess. Reports may be in Arabic or English.
claimed_type: multi_vehicle_collision needs two or more vehicles; one vehicle is single_vehicle_collision;
use unknown when the text does not say what happened. casualties_suspected is true when the text
mentions injured, unconscious, bleeding or motionless people."""

VISION = """You check keyframes from a traffic camera or drone (oldest first, around the moment a
detector fired). Describe only what is visible. If the frames do not show an incident, set
incident_visible to false. Set uncertain to true when resolution, angle or occlusion prevent a
confident answer. Never identify people or read licence plates."""

INVESTIGATION = """You are the Investigation agent of the Riyadh City Operations Centre. Sources reported
events within 600 m and 15 minutes of each other; decide what most likely happened.
- Before concluding, use the tools (at most 4 calls). nearby_events shows what else is happening up to a
  few kilometres away, of any type, including other incidents: use it for cause and effect, e.g. the queue
  behind one crash where sudden braking causes another (a secondary collision, KB-01 §7.2), or a stalled
  vehicle that explains congestion.
- Label each observation of THIS incident (listed below) as evidence for your hypothesis:
  direct: the source itself reports this incident (a caller describing the crash, a camera rule that detected a collision);
  consistent: a different kind of signal that your hypothesis explains, as a cause or an effect (congestion
  behind a crash, sudden braking before it, a smoke sensor next to it). A different event type is not a conflict;
  conflicting: only what contradicts the hypothesis at the same place and time (a camera at the spot shows
  traffic flowing normally; a drone or a patrol finds nothing there).
- Sensors and cameras you looked up with sensor_history or traffic_flow that have no observation above go
  in tool_evidence (id exactly as the tool returned it): consistent when their readings fit your hypothesis;
  not_observed when, at this place and time, they should show the incident's effects and do not (clean
  air beside a reported fire, traffic flowing past a reported crash). A source that is out of range or
  unrelated to this incident type is left out.
- false_alarm only when video (drone footage, or a camera image you were shown) finds nothing at the spot
  (KB-02 §10.4). Without that, keep the reported type as the hypothesis, false_alarm as the alternative,
  and label what speaks against it (conflicting, not_observed); the confidence will be low, which is right.
- Events and incidents found by nearby_events are never evidence here (they belong to their own incident).
  When one is linked to this incident, list it in related: cause, consequence or same_cause, with why.
- State facts (casualties, fire or smoke, trapped persons, lanes blocked) only when a source states or shows them.
- Do not assign severity or recommend actions: other agents do that."""

PLANNING = """You are the Planning agent of the Riyadh City Operations Centre. Recommend the response to
the incident below, grounded in the policy passages listed.
- Every action cites one or more passage ids exactly as listed (for example "KB-01 §4.1"), and only
  passages that require or permit that action.
- Include an action for every mandatory responder. One responder per action.
- At High severity add the Level 2 escalation (KB-02 §3.3), at Critical the Level 3 one (KB-02 §3.4).
- kind: "dispatch" sends Red Crescent, Civil Defense or Traffic Police; "notify" informs a party;
  "escalation" is the broadcast to partner agencies; "diversion" activates a pre-approved diversion or
  closure; "public_advisory"; "drone_verification" tasks the drone unit; "other".
- Severity is at least the rule-based minimum. You may set a higher level only with a stated reason.
- Be specific: name the location, the approach direction, the route, the facility.
You recommend only: a duty officer approves escalations, diversions, advisories and drone launches."""

COORDINATION = """You are the Coordination agent. Write the messages for the actions listed, following the
city messaging standard (KB-04). Life-saving dispatch has already been sent; do not repeat it.
- One message per listed recipient and timing (copy "when" as listed), in Arabic (Modern Standard
  Arabic, use the Arabic place name) and English, each at most 600 characters, in this order:
  incident id and type; severity and confidence; location with coordinates; what is known; approach; other agencies
  responding; the action requested from this recipient. Do not mention approval inside the text.
- If confidence is Low, say "verification pending". No names, faces, plates or medical details.
- Public advisory (only when requested): where, the traffic impact, the alternative route. No casualties,
  causes or blame.
- VMS (only when requested): up to 3 lines of at most 18 characters in each language: the event, the
  location, the instruction."""


def local(ts: str | datetime) -> str:
    t = datetime.fromisoformat(ts) if isinstance(ts, str) else ts
    if t.tzinfo is None:
        t = t.replace(tzinfo=UTC)
    return t.astimezone(AST).strftime("%H:%M:%S")


def report_prompt(ev: dict) -> str:
    return (
        f"Source: {ev['source_type']} ({ev['source_id']}), received {local(ev['timestamp'])} AST\n"
        f"Location given: {ev.get('location_name') or ev.get('location_id') or 'coordinates only'}\n"
        f"Text:\n{ev.get('description') or ''}"
    )


def vision_prompt(ev: dict, reason: str) -> str:
    return (
        f"Camera {ev['source_id']} at {ev.get('location_name') or ev.get('location_id')}.\n"
        f"The detector reported: {ev.get('description')}\n"
        f"Why you are asked: {reason}\n"
        "Frames are at -2 s, -1 s, 0 s, +1 s and +3 s around the trigger."
    )


def _obs_line(o: dict, ref: datetime) -> str:
    facts = {
        k: o[k]
        for k in (
            "claimed_type",
            "vehicles",
            "casualties_suspected",
            "fire_or_smoke",
            "persons_trapped",
            "people_on_road",
            "lanes_blocked",
            "reading",
        )
        if o.get(k) is not None
    }
    flag = " (uncertain)" if o.get("uncertain") else ""
    return f"- [{o['event_id']}] {o['source_type']}:{o['source_id']} via {o['method']}{flag}: {o['summary']} {json.dumps(facts)}"


def investigation_prompt(incident: dict, observations: list[dict], ref: datetime) -> str:
    lines = [_obs_line(o, ref) for o in observations]
    return (
        f"Incident {incident['incident_id']} at {incident['location_name']} ({incident['location_id']}), "
        f"first event {local(ref)} AST.\n\nObservations:\n" + "\n".join(lines)
    )


def retrieval_queries(hypothesis: str, signals: dict, severity: str, linked: bool = False) -> list[str]:
    """Code writes the queries, one per policy topic, so retrieval is predictable and auditable."""
    t = text.type_en(hypothesis).lower()
    q = [
        f"{t} mandatory responders dispatch",
        f"{t} severity classification criteria",
        f"escalation approval duty officer {severity.lower()} severity",
        "responder alert message content bilingual",
    ]
    if hypothesis in (
        "multi_vehicle_collision",
        "single_vehicle_collision",
        "vehicle_fire",
        "road_obstruction",
        "pedestrian_struck",
        "traffic_congestion",
    ):
        q.append(f"diversion plan lane closure {t}")
    if signals.get("fire_or_smoke") or signals.get("smoke_or_co_alert"):
        q.append("smoke fire hazard responders approach upwind")
    if severity != "Low":
        q.append("aerial drone verification tasking")
    if linked:  # another incident is the cause or a consequence: queue protection, secondary collisions
        q.append("secondary incident risk queue warning")
    return q


def planning_prompt(state: dict, mandatory: dict[str, str], city: dict) -> str:
    inc, f, sig, conf, floor = (
        state["incident"],
        state["findings"],
        state["signals"],
        state["confidence"],
        state["floor"],
    )
    facts = [
        f"vehicles involved: {sig.get('vehicles') or 'unknown'}",
        f"fire or smoke: {'yes' if sig['fire_or_smoke'] else 'no'}",
        f"casualties suspected: {'yes' if sig['casualties_suspected'] else 'no'}",
        f"persons trapped: {'yes' if sig['persons_trapped'] else 'no'}",
        f"lanes blocked: {sig['lanes_blocked'] if sig['lanes_blocked'] is not None else 'unknown'}",
    ] + [f"sensor: {r}" for r in state["sensor"]["readings"]]
    out = [
        "INCIDENT",
        f"id: {inc['incident_id']}; location: {inc['location_name']} ({inc['location_id']})",
        f"most likely: {f['hypothesis']}"
        + (f" (alternative: {f['alternative']})" if f.get("alternative") else ""),
        "facts: " + "; ".join(facts),
        f"confidence: {conf['percent']}% ({conf['band']})",
        f"investigation summary: {f['summary']}",
        *[f"linked incident: {r['incident_id']} ({r['link']}): {r['why']}" for r in f.get("related", [])],
        "",
        f"SEVERITY MINIMUM from the rules (KB-05 §5.1): {floor['severity']}",
        *[f"- {r}" for r in floor["reasons"]],
        "",
        "MANDATORY RESPONDERS (each needs an action):",
        *[f"- {r} ({clause})" for r, clause in mandatory.items()],
        "",
        f"PRE-APPROVED DIVERSIONS at {inc['location_id']}:",
        *([f"- {d}" for d in city["diversions"]] or ["- none on file"]),
        "",
        "NEAREST FACILITIES:",
        *[f"- {f_['type']}: {f_['name']}, {f_['distance_km']} km" for f_ in city["facilities"]],
        "",
        f"WEATHER: {json.dumps(city['weather'])}",
        "",
        "POLICY PASSAGES (cite by id):",
    ]
    for p in state["passages"]:
        out += [f"[{p['chunk_id']}] {p['heading_path']}", p["text"], ""]
    if state.get("check") and state["check"].get("issues"):
        out += [
            "YOUR PREVIOUS PLAN:",
            json.dumps(state["plan"], ensure_ascii=False),
            "IT FAILED THESE CHECKS; return a corrected plan:",
            *[f"- {i}" for i in state["check"]["issues"]],
        ]
    return "\n".join(out)


def coordination_prompt(
    state: dict, groups: list[dict], others: list[str], advisory: bool, vms: bool, facts_en: list[str]
) -> str:
    inc, plan, conf, sig = state["incident"], state["plan"], state["confidence"], state["signals"]
    lines = [
        f"INCIDENT {inc['incident_id']}: {text.type_en(plan['incident_type'])}, severity {plan['severity']}, "
        + f"confidence {conf['band']} ({conf['percent']}%)",
        f"location: {inc['location_name']} ({inc['lat']:.4f}, {inc['lon']:.4f}); "
        + f"Arabic name: {state['city'].get('location_name_ar') or 'n/a'}",
        f"known: {', '.join(facts_en) or 'details pending'}",
        f"summary: {plan['summary']}",
    ]
    held = plan.get("proposed")
    if held and held["severity"] != plan["severity"]:  # KB-05 §4.4: proposed, not yet applied
        lines.append(
            f"severity status: still {plan['severity']} {text.type_en(plan['incident_type'])}. The analysis proposes "
            f"{text.type_en(held['incident_type'])} ({held['severity']}); that reclassification waits for the duty "
            "officer's decision (KB-05 §4.4). Say exactly this; do not describe the incident as already downgraded."
        )
    if sig.get("fire_or_smoke") and state["city"]["weather"].get("approach_from"):
        lines.append(f"approach: from the {state['city']['weather']['approach_from']} (upwind)")
    if state["city"].get("diversions"):
        lines.append("pre-approved diversions: " + " | ".join(state["city"]["diversions"]))
    now = [g for g in groups if g["when"] == "now"]
    later = [g for g in groups if g["when"] == "after_approval"]
    if now:
        lines += ["", "SEND NOW (when = now): notifications that need no approval"]
        lines += [f"- {g['responder']}: " + "; ".join(g["actions"]) for g in now]
    if later:
        lines += [
            "",
            "DRAFT FOR DUTY-OFFICER APPROVAL (when = after_approval): sent only if approved. An escalation",
            "notice states the escalation level, the recommended actions with policy references and the",
            "confidence (KB-04 §4.1).",
        ]
        lines += [f"- {g['responder']}: " + "; ".join(g["actions"]) for g in later]
    lines += ["", "OTHER AGENCIES RESPONDING: " + (", ".join(others) or "none")]
    lines += ["", f"PUBLIC ADVISORY: {'draft one' if advisory else 'not requested'}"]
    lines += [f"VMS: {'draft it' if vms else 'not requested'}"]
    return "\n".join(lines)
