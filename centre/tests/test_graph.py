"""The incident graph end to end with a fake language model and in-memory stores.

Checks the routing and the safeguards, not the model's judgement: life-safety dispatch before
approval, the approval pause and resume, plan regeneration, severity minimum, degraded mode.
"""

import re
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from cognicity.agents.graph import Deps, build_graph
from cognicity.agents.models import (
    CoordinationOutput,
    Findings,
    PlanOutput,
    ReportExtraction,
)
from cognicity.llm import LLMError

T0 = datetime(2026, 12, 15, 9, 0, tzinfo=UTC)


def ev(eid, source_type, source_id, event_type, at_s, description, payload=None):
    return {
        "event_id": eid,
        "source_type": source_type,
        "source_id": source_id,
        "event_type": event_type,
        "timestamp": (T0 + timedelta(seconds=at_s)).isoformat(),
        "location": {"lat": 24.7413, "lon": 46.6578},
        "location_id": "INT-A",
        "description": description,
        "payload": payload or {},
        "media": None,
    }


EVENTS = [
    ev("e-cam", "camera", "cam-int-a-01", "congestion", -90, "Heavy congestion", {"vehicles_on_road": 22}),
    ev(
        "e-smoke",
        "sensor",
        "env-int-a-01",
        "sensor_threshold",
        -50,
        "Smoke above threshold",
        {"metric": "smoke_obscuration", "value": 5.3, "unit": "%/m", "threshold": 4.0, "consecutive_over": 2},
    ),
    ev("e-cit", "citizen", "citizen-app", "citizen_report", 0, "Two cars crashed, smoke from one of them."),
]

KB = {
    "KB-01 §4.1": "Multi-vehicle collision: dispatch Red Crescent, Traffic Police, Traffic Management.",
    "KB-01 §4.3": "Collision with fire or smoke: also dispatch Civil Defense.",
    "KB-02 §2.2": "High severity: notify the COC duty officer.",
    "KB-02 §5.1": "Escalations at High need duty officer confirmation; life-saving dispatch is never delayed.",
    "KB-02 §10.2": "Multi-vehicle collision is High.",
    "KB-01 §10.2": "Diversion plans for collisions at High.",
    "KB-03 §4.1": "Smoke above alert: notify Civil Defense and the environment authority.",
    "KB-03 §10.1": "Incidents at Medium or above are recommended for drone verification.",
    "KB-05 §5.1": "Minimum severity by rules.",
    "KB-04 §3.1": "Alert field order.",
}


def passage(cid):
    return {
        "chunk_id": cid,
        "doc_id": cid[:5],
        "section": cid[7:],
        "heading_path": f"{cid[:5]} > x",
        "text": KB.get(cid, "text"),
        "score": 0.0,
        "matched_by": ["rule"],
    }


def act(action, kind, responder, cites, priority="high"):
    return {"action": action, "kind": kind, "responder": responder, "priority": priority, "citations": cites}


GOOD_ACTIONS = [
    act("Dispatch EMS", "dispatch", "red_crescent", ["KB-01 §4.1"], "immediate"),
    act(
        "Dispatch Civil Defense, approach from the north-west",
        "dispatch",
        "civil_defense",
        ["KB-01 §4.3"],
        "immediate",
    ),
    act("Dispatch Traffic Police", "dispatch", "traffic_police", ["KB-01 §4.1"], "immediate"),
    act("Set signal plans and VMS", "notify", "traffic_management", ["KB-01 §4.1"]),
    act("Notify the environment authority", "notify", "environment_authority", ["KB-03 §4.1"]),
    act("Notify the COC duty officer", "notify", "coc_duty_officer", ["KB-02 §2.2"]),
    act("Broadcast escalation to partner agencies", "escalation", "coc_duty_officer", ["KB-02 §5.1"]),
    act(
        "Activate diversion: northbound via Al Takhassusi St",
        "diversion",
        "traffic_management",
        ["KB-01 §10.2"],
    ),
    act("Task the drone unit to verify", "drone_verification", "drone_unit", ["KB-03 §10.1"]),
]


def plan(actions=GOOD_ACTIONS, severity="High"):
    return PlanOutput(
        incident_type="multi_vehicle_collision",
        severity=severity,
        severity_reason="KB-02 §10.2",
        summary="Two-vehicle collision with smoke at Intersection A.",
        actions=actions,
    )


class FakeLLM:
    def __init__(
        self, plans=None, down=False, nearby=None, related=None, extra_evidence=(), readings=(), flows=None
    ):
        self.extra_evidence, self.readings, self.flows = list(extra_evidence), list(readings), flows
        self.plans = list(plans or [plan()])
        self.down = down
        self.nearby, self.related = nearby, related or []
        self.calls: list[str] = []
        self.prompts: dict[str, str] = {}

    def structured(
        self, *, purpose, system, prompt, schema, images=None, history=None, record=None, temperature=0.2
    ):
        self.calls.append(purpose)
        self.prompts[purpose] = prompt
        if self.down:
            raise LLMError("service unavailable")
        if schema is ReportExtraction:
            return ReportExtraction(
                claimed_type="multi_vehicle_collision",
                vehicles=2,
                casualties_suspected=False,
                fire_or_smoke=True,
                persons_trapped=False,
                people_on_road=False,
                summary="Two cars collided; smoke from one.",
            )
        if schema is PlanOutput:
            return self.plans.pop(0) if len(self.plans) > 1 else self.plans[0]
        if schema is CoordinationOutput:
            msgs = []
            for when, header in (("now", "SEND NOW"), ("after_approval", "DRAFT FOR DUTY-OFFICER APPROVAL")):
                if header in prompt:
                    section = prompt.split(header, 1)[1].split("\n\n", 1)[0]
                    for r in re.findall(r"^- (\w+): ", section, re.MULTILINE):
                        msgs.append(
                            {
                                "responder": r,
                                "when": when,
                                "message_en": f"{when} {r}",
                                "message_ar": f"رسالة {r}",
                            }
                        )
            return CoordinationOutput(
                messages=msgs,
                public_advisory_en="Use Al Takhassusi St.",
                public_advisory_ar="استخدم شارع التخصصي.",
                vms_en=["ACCIDENT AHEAD", "KING ABDULLAH RD AT INT-A", "USE TAKHASSUSI ST"],
                vms_ar=["حادث أمامك", "طريق الملك عبدالله", "استخدم التخصصي"],
            )
        raise AssertionError(schema)

    def tool_loop(self, *, purpose, system, prompt, tools, declarations, schema, max_steps, record):
        self.calls.append(purpose)
        if self.down:
            raise LLMError("service unavailable")
        log = [{"tool": "sensor_history", "args": {}, "result": tools["sensor_history"]()}]
        if self.nearby is not None:
            log.append({"tool": "nearby_events", "args": {}, "result": self.nearby})
        if self.flows is not None:
            log.append({"tool": "traffic_flow", "args": {}, "result": self.flows})
        return Findings(
            hypothesis="multi_vehicle_collision",
            evidence=[
                {"event_id": "e-cit", "relation": "direct", "why": "caller describes the crash"},
                {"event_id": "e-cam", "relation": "consistent", "why": "queue behind the crash"},
                {"event_id": "e-smoke", "relation": "consistent", "why": "smoke next to it"},
                *self.extra_evidence,
            ],
            tool_evidence=self.readings,
            casualties_suspected=False,
            fire_or_smoke=True,
            persons_trapped=False,
            lanes_blocked=2,
            related=self.related,
            summary="Two-car collision with smoke.",
        ), log


class FakeTools:
    def __init__(self, *a):
        pass

    def functions(self):
        return {"sensor_history": lambda **kw: [{"sensor": "env-int-a-01", "peak": 6.3, "over": 8}]}


def make(llm, prior_approvals=None, prior_recipients=None):
    store = {"trace": [], "incident": {}}
    deps = Deps(
        prior_approvals=lambda iid, run: prior_approvals or {},
        prior_recipients=lambda iid, run: prior_recipients or {},
        llm=llm,
        trace=lambda iid, run, node, kind, payload: store["trace"].append((node, kind, payload)),
        update_incident=lambda iid, run, **f: store["incident"].update(f) or True,
        retrieve=lambda queries: ([passage(c) for c in ("KB-01 §4.1", "KB-01 §4.3", "KB-04 §3.1")], False),
        get_chunks=lambda ids: [passage(c) for c in ids],
        tools_for=FakeTools,
        declarations=[],
        prior_observations=lambda iid: {},
        prior_dispatches=lambda iid, run: set(),
        run_stats=lambda iid, run: {"calls": len(llm.calls)},
        media_root=Path("."),
    )
    return build_graph(deps, InMemorySaver()), store


STATE = {
    "incident_id": "INC-1",
    "run": 1,
    "incident": {
        "incident_id": "INC-1",
        "lat": 24.7413,
        "lon": 46.6578,
        "location_id": "INT-A",
        "location_name": "Intersection A",
    },
    "events": EVENTS,
    "city": {
        "diversions": ["Northbound via Al Takhassusi St"],
        "facilities": [],
        "weather": {"approach_from": "north-west"},
    },
    "degraded": [],
    "messages": [],
}
CFG = {"configurable": {"thread_id": "INC-1:1"}}


def test_happy_path_pauses_for_approval_after_life_safety_dispatch():
    g, store = make(FakeLLM())
    out = g.invoke(STATE, CFG)
    assert "__interrupt__" in out
    request = out["__interrupt__"][0].value
    assert {a["kind"] for a in request["actions"]} == {"escalation", "diversion", "drone_verification"}
    # before any approval: life-saving dispatch (KB-02 §5.1) and plain notifications (KB-05 §3.5)
    by_mode = {}
    for m in out["messages"]:
        by_mode.setdefault(m["mode"], set()).add(m["recipient"])
    assert by_mode["immediate"] == {"red_crescent", "civil_defense", "traffic_police"}
    assert by_mode["automatic"] == {"traffic_management", "environment_authority", "coc_duty_officer"}
    civil = next(m for m in out["messages"] if m["recipient"] == "civil_defense")
    assert "north-west" in civil["message_en"] and "2 vehicles" in civil["message_en"]
    assert "Requested: fire and rescue" in civil["message_en"] and "المطلوب" in civil["message_ar"]
    # the officer is shown the drafts that will be sent
    drafts = {d["recipient"]: d for d in request["drafts"]}
    assert set(drafts) == {"coc_duty_officer", "traffic_management", "drone_unit"}
    assert drafts["coc_duty_officer"]["channel"] == "escalation broadcast"
    assert store["incident"]["status"] == "awaiting_approval"
    # ...and the assessment behind them, as a draft report
    draft = store["incident"]["report"]
    assert (
        draft["draft"] and draft["incident_type"] == "multi_vehicle_collision" and draft["supporting_sources"]
    )
    assert {a["status"] for a in draft["actions"] if a["needs_approval"]} == {"drafted"}

    out = g.invoke(Command(resume={"decision": "approve", "officer": "officer-1"}), CFG)
    released = [m for m in out["messages"] if m["mode"] == "after_approval"]
    assert {m["recipient"] for m in released} == set(drafts)
    assert all(m["message_en"] == drafts[m["recipient"]]["message_en"] for m in released)  # sent as approved
    r = out["report"]
    assert r["incident_type"] == "multi_vehicle_collision"
    assert r["severity"] == "High"
    assert r["confidence"]["band"] == "High" and 85 <= r["confidence"]["percent"] <= 95
    status = {a["kind"]: a["status"] for a in r["actions"]}
    assert status["diversion"] == "sent_after_approval"
    assert status["dispatch"] == "sent"
    assert r["public_advisory"]["en"]
    assert all(len(line) <= 18 for line in r["vms"]["en"])  # the 25-character line was cut (KB-04 §6.1)
    assert {"KB-01 §4.1", "KB-02 §10.2"} <= {s["chunk_id"] for s in r["supporting_sources"]}
    assert not r["manual_review"] and not r["held_drafts"]
    assert store["incident"]["status"] == "active"


def test_officer_edit_rewrites_drafts_and_partial_approval_holds_the_rest():
    llm = FakeLLM()
    g, _ = make(llm)
    req = g.invoke(STATE, CFG)["__interrupt__"][0].value
    escalation = next(a["index"] for a in req["actions"] if a["kind"] == "escalation")
    out = g.invoke(
        Command(
            resume={
                "decision": "edit",
                "officer": "officer-1",
                "severity": "Critical",
                "actions": [escalation],
            }
        ),
        CFG,
    )
    r = out["report"]
    assert r["severity"] == "Critical"
    assert llm.calls.count("coordination") == 2  # drafts rewritten for the new severity
    status = {a["kind"]: a["status"] for a in r["actions"]}
    assert status["escalation"] == "sent_after_approval" and status["diversion"] == "rejected"
    assert r["public_advisory"] is None and r["vms"] is None  # no advisory without the diversion (KB-04 §5.3)
    assert {h["recipient"] for h in r["held_drafts"]} == {"traffic_management", "drone_unit"}


def test_failed_check_regenerates_the_plan():
    bad = plan(actions=[a for a in GOOD_ACTIONS if a["responder"] != "civil_defense"])
    llm = FakeLLM(plans=[bad, plan()])
    g, _ = make(llm)
    out = g.invoke(STATE, CFG)
    assert llm.calls.count("planning#1") == 1 and llm.calls.count("planning#2") == 1
    assert out["check"]["ok"] and out["attempts"] == 2


def test_plan_that_keeps_failing_is_completed_by_policy_and_flagged():
    bad = plan(
        actions=[act("Dispatch EMS", "dispatch", "red_crescent", ["KB-99 §1.1"], "immediate")],
        severity="Medium",
    )
    llm = FakeLLM(plans=[bad])
    g, _ = make(llm)
    out = g.invoke(STATE, CFG)
    assert out["attempts"] == 3  # the first plan plus two regenerations (KB-05 §6.2)
    assert out["manual_review"] is True
    assert out["plan"]["severity"] == "High"  # never below the rule minimum
    responders = {a["responder"] for a in out["plan"]["actions"]}
    assert {"civil_defense", "traffic_police", "coc_duty_officer"} <= responders
    kinds = {a["kind"] for a in out["plan"]["actions"] if a.get("added_by") == "policy"}
    assert {"escalation", "diversion", "drone_verification"} <= kinds  # KB-02 §3.3, KB-01 §10.2, KB-03 §10.1


def test_model_outage_still_classifies_and_dispatches():
    llm = FakeLLM(down=True)
    g, _ = make(llm)
    out = g.invoke(STATE, CFG)
    assert out["findings"]["hypothesis"] == "multi_vehicle_collision"
    assert out["plan"]["severity"] == "High"
    assert {m["recipient"] for m in out["messages"]} >= {"red_crescent", "civil_defense", "traffic_police"}
    assert any(d.startswith("planning: rule template") for d in out["degraded"])
    assert "__interrupt__" in out  # the rule plan still asks the officer for the gated actions
    assert {"escalation", "diversion", "drone_verification"} <= {a["kind"] for a in out["plan"]["actions"]}


def test_timeout_releases_escalation_but_not_diversion():
    g, _ = make(FakeLLM())
    g.invoke(STATE, CFG)
    out = g.invoke(Command(resume={"decision": "timeout", "officer": "system"}), CFG)
    status = {a["kind"]: a["status"] for a in out["report"]["actions"]}
    assert status["escalation"] == "sent_on_timeout"  # not "after approval": nobody approved it
    assert status["diversion"] == "awaiting_human"
    assert status["drone_verification"] == "awaiting_human"
    groups = {o["title"]: o["items"] for o in out["report"]["outcome"]}
    assert "Sent after the duty officer's decision" not in groups
    assert groups["Sent when nobody decided in time (KB-02 §5.3)"] == ["escalation broadcast"]
    assert out["report"]["public_advisory"] is None  # no advisory without an active diversion (KB-04 §5.3)
    assert out["report"]["manual_review"] is True


@pytest.mark.parametrize("decision", ["reject"])
def test_reject_keeps_life_safety_and_drops_gated(decision):
    g, _ = make(FakeLLM())
    g.invoke(STATE, CFG)
    out = g.invoke(Command(resume={"decision": decision, "officer": "officer-1", "note": "not needed"}), CFG)
    status = {a["kind"]: a["status"] for a in out["report"]["actions"]}
    assert status["dispatch"] == "sent"
    assert status["diversion"] == "rejected"


def test_links_to_other_incidents_must_come_from_the_tool():
    """A secondary collision in the queue of an earlier crash: the link reaches planning and the report;
    a link to an incident the tool never returned is dropped, like an unretrieved citation."""
    nearby = {
        "other_incidents": [
            {
                "incident_id": "INC-0",
                "type": "multi_vehicle_collision",
                "distance_m": 950,
                "direction": "north",
            }
        ],
        "events": [],
    }
    related = [
        {"incident_id": "INC-0", "link": "cause", "why": "this crash is at the tail of INC-0's queue"},
        {"incident_id": "INC-9", "link": "cause", "why": "invented"},
    ]
    llm = FakeLLM(nearby=nearby, related=related)
    g, _ = make(llm)
    out = g.invoke(STATE, CFG)
    links = out["findings"]["related"]
    assert [r["incident_id"] for r in links] == ["INC-0"]
    assert "linked incident: INC-0 (cause)" in llm.prompts["planning#1"]
    out = g.invoke(Command(resume={"decision": "approve", "officer": "officer-1"}), CFG)
    assert out["report"]["related_incidents"][0]["incident_id"] == "INC-0"


def test_collision_vehicle_count_accepts_a_list_or_a_number():
    """The edge sends the vehicle classes (a list); scenarios and other producers may send a count."""
    from cognicity.agents.graph import rule_observation

    base = {"event_id": "e", "source_type": "camera", "source_id": "c", "event_type": "collision_suspected"}
    assert rule_observation({**base, "payload": {"vehicles": ["car", "truck"]}}).vehicles == 2
    assert rule_observation({**base, "payload": {"vehicles": 3}}).vehicles == 3
    assert rule_observation({**base, "payload": {}}).vehicles is None


def test_rerun_does_not_ask_again_for_what_was_approved():
    """Run 2 (new evidence) keeps run 1's approvals for the same action and agency at the same
    severity, and asks only for what is new; the release records approvals for later runs."""
    approved = {("diversion", "traffic_management"): "High", ("escalation", "coc_duty_officer"): "High"}
    g, store = make(FakeLLM(), prior_approvals=approved)
    out = g.invoke({**STATE, "run": 2}, {"configurable": {"thread_id": "INC-1:2"}})
    request = out["__interrupt__"][0].value
    assert {a["kind"] for a in request["actions"]} == {"drone_verification"}
    assert {dft["recipient"] for dft in request["drafts"]} == {"drone_unit"}
    out = g.invoke(
        Command(resume={"decision": "approve", "officer": "o"}), {"configurable": {"thread_id": "INC-1:2"}}
    )
    st = {a["kind"]: a["status"] for a in out["report"]["actions"]}
    assert st["diversion"] == st["escalation"] == "approved_earlier"
    assert st["drone_verification"] == "sent_after_approval"
    assert {m["recipient"] for m in out["messages"] if m["mode"] == "after_approval"} == {"drone_unit"}
    granted = [p for node, kind, p in store["trace"] if (node, kind) == ("release", "approved")]
    assert granted == [
        {"actions": [{"kind": "drone_verification", "responder": "drone_unit", "severity": "High"}]}
    ]


def test_higher_severity_asks_again():
    g, _ = make(FakeLLM(), prior_approvals={("escalation", "coc_duty_officer"): "Medium"})
    out = g.invoke({**STATE, "run": 2}, {"configurable": {"thread_id": "INC-1:2b"}})
    assert "escalation" in {a["kind"] for a in out["__interrupt__"][0].value["actions"]}


def test_no_second_flight_once_the_drone_has_verified():
    """The planner recommends a flight (KB-03 10.1); once drone footage supports the incident,
    the flight is dropped from the plan instead of asking the officer to approve a second one."""
    drone = ev(
        "e-drone",
        "drone",
        "drone-tello-01",
        "drone_verification",
        30,
        "Drone sees 2 vehicles in contact",
        {"vehicles": 2, "persons": 0},
    )
    llm = FakeLLM(
        extra_evidence=[{"event_id": "e-drone", "relation": "direct", "why": "aerial view of the crash"}]
    )
    g, _ = make(llm)
    out = g.invoke({**STATE, "events": [*EVENTS, drone]}, {"configurable": {"thread_id": "INC-1:d"}})
    kinds = {a["kind"] for a in out["__interrupt__"][0].value["actions"]}
    assert "drone_verification" not in kinds and kinds == {"escalation", "diversion"}


def test_looked_up_readings_count_only_when_a_tool_returned_them_and_only_once():
    """A camera the investigation looked up that shows no queue lowers the confidence; a sensor
    already counted as an incident event, and a source no tool returned, are ignored."""
    readings = [
        {"source": "cam-int-a-02", "relation": "not_observed", "why": "traffic flows normally past the spot"},
        {"source": "env-int-a-01", "relation": "consistent", "why": "already an event of this incident"},
        {"source": "cam-made-up", "relation": "consistent", "why": "never returned by a tool"},
    ]
    flows = [{"camera": "cam-int-a-02", "vehicles": 9, "stopped": 0, "mean_speed": 0.7}]
    base, _ = make(FakeLLM())
    plain = base.invoke(STATE, {"configurable": {"thread_id": "INC-1:r0"}})["confidence"]
    g, _ = make(FakeLLM(readings=readings, flows=flows))
    conf = g.invoke(STATE, {"configurable": {"thread_id": "INC-1:r1"}})["confidence"]
    looked_up = [c for c in conf["contributions"] if c["method"] == "reading"]
    assert [(c["source"], c["relation"]) for c in looked_up] == [("camera:cam-int-a-02", "not_observed")]
    assert looked_up[0]["delta_logit"] < 0 and conf["score"] < plain["score"]


def test_no_false_alarm_without_video_verification():
    """KB-02 §10.4: one citizen reports a car fire, the sensor and camera show nothing. Without a
    drone or camera image, the report stands as an unverified vehicle fire with the evidence
    turned round; after a drone flight, false alarm is allowed."""
    from cognicity.agents.graph import false_alarm_needs_video

    cit = {
        "event_id": "c",
        "source_type": "citizen",
        "source_id": "app",
        "method": "llm_text",
        "claimed_type": "vehicle_fire",
    }
    f = {
        "hypothesis": "false_alarm",
        "alternative": None,
        "evidence": [{"event_id": "c", "relation": "conflicting", "why": "nothing else agrees"}],
        "tool_evidence": [
            {"source": "env-int-b-01", "source_type": "sensor", "relation": "consistent", "why": "clean air"}
        ],
        "summary": "Likely a false alarm.",
    }
    kept = false_alarm_needs_video(f, [cit])
    assert kept["hypothesis"] == "vehicle_fire" and kept["alternative"] == "false_alarm"
    assert kept["evidence"][0]["relation"] == "direct"
    assert kept["tool_evidence"][0]["relation"] == "not_observed"
    assert "KB-02 §10.4" in kept["summary"]
    drone = {"event_id": "d", "source_type": "drone", "source_id": "drone-tello-01", "method": "rule"}
    assert false_alarm_needs_video(f, [cit, drone])["hypothesis"] == "false_alarm"


@pytest.mark.parametrize(
    ("resume", "severity", "status"),
    [
        ({"decision": "approve", "officer": "o"}, "High", "approved"),
        ({"decision": "timeout", "officer": "system"}, "Critical", "awaiting_human"),
    ],
)
def test_a_rerun_proposes_a_downgrade_but_only_a_person_applies_it(resume, severity, status):
    """KB-05 §4.4, KB-02 §13.1: new evidence may lower the assessed severity, but the incident keeps
    its standing severity until the duty officer approves the reclassification; a timeout changes
    nothing (only the escalation broadcast proceeds on timeout)."""
    standing = {**STATE["incident"], "incident_type": "multi_vehicle_collision", "severity": "Critical"}
    g, _ = make(FakeLLM())  # the planner now says High
    cfg = {"configurable": {"thread_id": f"INC-1:2-{resume['decision']}"}}
    out = g.invoke({**STATE, "run": 2, "incident": standing}, cfg)
    request = out["__interrupt__"][0].value
    assert request["severity"] == "Critical"
    held = [a for a in request["actions"] if a["kind"] == "reclassification"]
    assert len(held) == 1 and "(Critical) to multi vehicle collision (High)" in held[0]["action"]
    assert held[0]["index"] not in {i for dft in request["drafts"] for i in dft["action_index"]}  # no message
    out = g.invoke(Command(resume=resume), cfg)
    assert out["report"]["severity"] == severity
    assert {a["kind"]: a["status"] for a in out["report"]["actions"]}["reclassification"] == status
    assert any(r.startswith("Held at") for r in out["report"]["severity_reasons"]) == (severity == "Critical")


def test_an_approved_flight_that_could_not_launch_is_reported_as_not_flown():
    g, _ = make(FakeLLM())
    cfg = {"configurable": {"thread_id": "INC-1:nf"}}
    g.invoke(STATE, cfg)
    out = g.invoke(
        Command(
            resume={"decision": "approve", "officer": "o", "flight": {"error": "drone-tello-01 is busy"}}
        ),
        cfg,
    )
    st = {a["kind"]: a["status"] for a in out["report"]["actions"]}
    assert st["drone_verification"] == "not_flown" and st["diversion"] == "sent_after_approval"
    from cognicity.agents.report import to_markdown

    assert "Drone not flown: drone-tello-01 is busy." in to_markdown(out["report"])


@pytest.mark.parametrize(
    ("resume", "stood_down"),
    [
        ({"decision": "approve", "officer": "o"}, ["emergency_director"]),
        ({"decision": "timeout", "officer": "system"}, []),
    ],
)
def test_a_confirmed_reclassification_stands_down_the_agencies_no_longer_needed(resume, stood_down):
    """KB-04 §8.1, KB-02 §7.2: when the officer confirms a downgrade, every agency alerted earlier
    that the new plan does not need gets a stand-down with the id, the time and the reason. Agencies
    still in the plan and the officer who decided get none; an unconfirmed downgrade stands nobody down."""
    standing = {**STATE["incident"], "incident_type": "multi_vehicle_collision", "severity": "Critical"}
    alerted = {"red_crescent": 1, "emergency_director": 1, "coc_duty_officer": 1}
    g, store = make(FakeLLM(), prior_recipients=alerted)  # the planner now says High
    cfg = {"configurable": {"thread_id": f"INC-1:sd-{resume['decision']}"}}
    g.invoke({**STATE, "run": 2, "incident": standing}, cfg)
    out = g.invoke(Command(resume=resume), cfg)
    sd = [m for m in out["report"]["messages"] if m["channel"] == "stand_down"]
    assert [m["recipient"] for m in sd] == stood_down
    if stood_down:
        m = sd[0]
        assert m["sent_at"] and m["message_ar"]
        assert m["message_en"].startswith("INC-1 | STAND DOWN | ")
        assert (
            "Multi-vehicle collision (Critical) reclassified as Multi-vehicle collision (High)"
            in m["message_en"]
        )
        parts = {p["title"]: p["items"] for p in out["report"]["outcome"]}
        assert parts["Stood down (KB-04 §8.1)"] == ["Emergency management director"]
        assert ("release", "message", m) in store["trace"]
