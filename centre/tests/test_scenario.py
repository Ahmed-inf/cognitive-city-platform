"""The scripted duty-officer decision of a scenario."""

from cognicity.scenario import scripted_decision

REQUEST = {
    "actions": [
        {"index": 2, "kind": "escalation"},
        {"index": 3, "kind": "diversion"},
        {"index": 5, "kind": "drone_verification"},
    ]
}


def test_a_scripted_decision_approves_everything_by_default():
    d = scripted_decision({"decision": "approve", "officer": "o"}, REQUEST)
    assert d == {"decision": "approve", "officer": "o"}  # actions None = all offered


def test_approve_kinds_approves_only_those_kinds():
    scripted = {
        "decision": "approve",
        "officer": "o",
        "approve_kinds": ["drone_verification", "reclassification"],
    }
    assert scripted_decision(scripted, REQUEST) == {"decision": "approve", "officer": "o", "actions": [5]}
    assert scripted_decision(scripted, {"actions": []})["actions"] == []


def test_a_list_gives_one_decision_per_approval_request_and_the_last_repeats():
    scripted = [
        {"decision": "approve", "officer": "o", "note": "fly first", "approve_kinds": ["drone_verification"]},
        {"decision": "approve", "officer": "o", "note": "confirm"},
    ]
    assert scripted_decision(scripted, REQUEST, 0) == {
        "decision": "approve",
        "officer": "o",
        "note": "fly first",
        "actions": [5],
    }
    assert scripted_decision(scripted, REQUEST, 1)["note"] == "confirm"
    assert scripted_decision(scripted, REQUEST, 5)["note"] == "confirm"
