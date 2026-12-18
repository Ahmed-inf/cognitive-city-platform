"""Policy as code: severity minimum (KB-02), mandatory responders, plan check, confidence."""

import pytest

from cognicity.agents import confidence, policy
from cognicity.agents.policy import Signals


@pytest.mark.parametrize(
    ("signals", "expected"),
    [
        (Signals("multi_vehicle_collision"), "High"),
        (Signals("multi_vehicle_collision", casualties_suspected=True, fire_or_smoke=True), "Critical"),
        (Signals("single_vehicle_collision"), "Medium"),
        (Signals("single_vehicle_collision", lanes_blocked=2), "High"),
        (Signals("traffic_congestion"), "Low"),
        (Signals("traffic_congestion", lanes_blocked=1), "Medium"),
        (Signals("hazardous_smoke", co_ppm=210), "Critical"),
        (Signals("dust_storm", pm10=450), "Medium"),
        (Signals("dust_storm", pm10=650), "High"),
        (Signals("pedestrian_on_road"), "Medium"),
        (Signals("road_obstruction", casualties_count=6), "Critical"),
    ],
)
def test_severity_floor(signals, expected):
    level, reasons = policy.severity_floor(signals)
    assert level == expected
    assert all(r.startswith("KB-02 §10.") for r in reasons)


def test_mandatory_responders_for_collision_with_smoke():
    req = policy.mandatory(
        Signals("multi_vehicle_collision", fire_or_smoke=True, smoke_or_co_alert=True), "High"
    )
    assert req["civil_defense"] == "KB-01 §4.3"
    assert {
        "red_crescent",
        "traffic_police",
        "traffic_management",
        "environment_authority",
        "coc_duty_officer",
    } <= set(req)
    assert "emergency_director" not in req
    assert "emergency_director" in policy.mandatory(Signals("multi_vehicle_collision"), "Critical")


def test_check_raises_severity_and_rejects_unretrieved_citations():
    plan = {
        "incident_type": "single_vehicle_collision",
        "severity": "Low",
        "actions": [
            {
                "action": "x",
                "kind": "dispatch",
                "responder": "traffic_police",
                "priority": "high",
                "citations": ["KB-01 §4.2"],
            },
            {
                "action": "y",
                "kind": "drone_verification",
                "responder": "drone_unit",
                "priority": "normal",
                "citations": ["KB-09 §1.1"],
            },
        ],
    }
    res = policy.check_plan(
        plan, Signals("single_vehicle_collision"), "Medium", {"KB-01 §4.2", "KB-03 §10.1"}
    )
    assert res.severity == "Medium" and res.raised_by_rule
    assert any("not retrieved: KB-09 §1.1" in i for i in res.issues)
    assert any("district_coordinator" in i for i in res.issues)


def test_gating():
    assert policy.is_gated({"kind": "diversion", "responder": "traffic_management"})
    assert not policy.is_gated({"kind": "dispatch", "responder": "red_crescent"})
    assert policy.is_life_safety({"kind": "dispatch", "responder": "civil_defense"})
    assert not policy.is_life_safety({"kind": "notify", "responder": "coc_duty_officer"})


OBS = {
    "cit": {"source_type": "citizen", "source_id": "app", "method": "llm_text"},
    "cam": {"source_type": "camera", "source_id": "cam-1", "method": "rule"},
    "cam2": {"source_type": "camera", "source_id": "cam-1", "method": "rule"},
    "smk": {"source_type": "sensor", "source_id": "env-1", "method": "rule"},
}


def test_confidence_example_is_high():
    c = confidence.fuse(
        [
            {"event_id": "cit", "relation": "direct"},
            {"event_id": "cam", "relation": "consistent"},
            {"event_id": "smk", "relation": "consistent"},
        ],
        OBS,
    )
    assert c["band"] == "High" and 0.85 <= c["score"] < 0.95


def test_confidence_repeated_source_counts_less_and_conflict_lowers():
    once = confidence.fuse([{"event_id": "cam", "relation": "direct"}], OBS)["score"]
    twice = confidence.fuse(
        [{"event_id": "cam", "relation": "direct"}, {"event_id": "cam2", "relation": "direct"}], OBS
    )
    assert twice["contributions"][1]["weight"] == 0.5
    conflict = confidence.fuse(
        [{"event_id": "cam", "relation": "direct"}, {"event_id": "smk", "relation": "conflicting"}], OBS
    )
    assert conflict["score"] < once < twice["score"]


def test_single_report_alone_is_not_high():
    assert confidence.fuse([{"event_id": "cit", "relation": "direct"}], OBS)["band"] != "High"


def test_high_needs_escalation():
    plan = {
        "incident_type": "multi_vehicle_collision",
        "severity": "High",
        "actions": [
            {
                "action": "x",
                "kind": "dispatch",
                "responder": "red_crescent",
                "priority": "high",
                "citations": ["KB-01 §4.1"],
            }
        ],
    }
    res = policy.check_plan(plan, Signals("multi_vehicle_collision"), "High", {"KB-01 §4.1"})
    assert any("KB-02 §3.3" in i for i in res.issues)


def test_no_drone_demanded_or_allowed_in_a_dust_storm():
    """KB-03 10.1 asks for a drone at Medium and above; KB-03 11.1 forbids flying in PM10 >= 600."""
    act = {
        "action": "a",
        "kind": "notify",
        "responder": "environment_authority",
        "priority": "high",
        "citations": [],
    }
    drone = {
        "action": "d",
        "kind": "drone_verification",
        "responder": "drone_unit",
        "priority": "normal",
        "citations": [],
    }
    dust = Signals("dust_storm", pm10=650)
    res = policy.check_plan(
        {"incident_type": "dust_storm", "severity": "High", "actions": [act]}, dust, "High", set()
    )
    assert not any("KB-03 §10.1" in i for i in res.issues)
    res = policy.check_plan(
        {"incident_type": "dust_storm", "severity": "High", "actions": [act, drone]}, dust, "High", set()
    )
    assert any("KB-03 §11.1" in i for i in res.issues)
    light = Signals("dust_storm", pm10=450)
    res = policy.check_plan(
        {"incident_type": "dust_storm", "severity": "Medium", "actions": [act]}, light, "Medium", set()
    )
    assert any("KB-03 §10.1" in i for i in res.issues)


def test_one_citizen_report_that_nothing_else_shows_is_low_confidence():
    """The unconfirmed-report scenario: a citizen alone is Medium; the sensor beside the reported
    fire reading clean air and the camera showing moving traffic bring it to Low (KB-02 §12.2)."""
    obs = {"c": {"source_type": "citizen", "source_id": "citizen-app", "method": "llm_text"}}
    alone = confidence.fuse([{"event_id": "c", "relation": "direct"}], obs)
    readings = [
        {"source": "env-int-b-01", "source_type": "sensor", "relation": "not_observed"},
        {"source": "cam-int-b-01", "source_type": "camera", "relation": "not_observed"},
    ]
    checked = confidence.fuse([{"event_id": "c", "relation": "direct"}], obs, readings)
    assert alone["band"] == "Medium" and checked["band"] == "Low"
