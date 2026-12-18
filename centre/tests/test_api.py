"""HTTP behaviour of the console API, with the stores replaced (no database needed)."""

import json
from datetime import UTC, datetime

from fastapi.testclient import TestClient

from cognicity import api, drone

REQUEST = {"actions": [{"index": 3, "kind": "diversion"}, {"index": 5, "kind": "drone_verification"}]}


def client(monkeypatch, decided=1, status="awaiting_approval"):
    monkeypatch.setattr(api, "_incident", lambda iid: {"approval": REQUEST, "status": status})
    monkeypatch.setattr(api.incidents, "decide", lambda iid, d: decided)
    return TestClient(api.app)


def test_approving_the_drone_action_launches_the_flight(monkeypatch):
    """KB-03 §10.4: the officer's approval of the drone verification is the operator's one-action
    confirmation; leaving it out, or rejecting, flies nothing."""
    flights = []
    monkeypatch.setattr(
        api.drone, "request_mission", lambda iid, op: flights.append((iid, op)) or {"mission_id": "M-1"}
    )
    c = client(monkeypatch)
    r = c.post("/api/incidents/INC-1/decision", json={"decision": "approve", "officer": "officer-1"})
    assert r.status_code == 202 and r.json()["flight"] == {"mission_id": "M-1"}
    assert flights == [("INC-1", "officer-1")]
    r = c.post(
        "/api/incidents/INC-1/decision", json={"decision": "edit", "officer": "officer-1", "actions": [3]}
    )
    assert r.json()["flight"] is None
    r = c.post(
        "/api/incidents/INC-1/decision", json={"decision": "reject", "officer": "officer-1", "actions": []}
    )
    assert r.json()["flight"] is None and len(flights) == 1


def test_an_offline_drone_does_not_undo_the_approval(monkeypatch):
    def offline(iid, op):
        raise drone.DroneError("drone-tello-01 is offline", 503)

    monkeypatch.setattr(api.drone, "request_mission", offline)
    r = client(monkeypatch).post(
        "/api/incidents/INC-1/decision", json={"decision": "approve", "officer": "o"}
    )
    assert (
        r.status_code == 202
        and r.json()["queued"]
        and r.json()["flight"] == {"error": "drone-tello-01 is offline"}
    )


def test_a_decision_on_an_incident_not_waiting_is_refused_and_flies_nothing(monkeypatch):
    flights, landed = [], []
    monkeypatch.setattr(
        api.drone, "request_mission", lambda iid, op: flights.append(iid) or {"mission_id": "M-1"}
    )
    monkeypatch.setattr(api.drone, "land", lambda op, drone_id=None: landed.append(op) or {})
    r = client(monkeypatch, status="active").post(
        "/api/incidents/INC-1/decision", json={"decision": "approve", "officer": "o"}
    )
    assert r.status_code == 409 and flights == []
    # it was waiting when checked, but the timeout sweeper decided first: the flight is landed again
    r = client(monkeypatch, decided=None).post(
        "/api/incidents/INC-1/decision", json={"decision": "approve", "officer": "o"}
    )
    assert r.status_code == 409 and flights == ["INC-1"] and landed == ["o"]


def test_the_flight_result_is_recorded_with_the_decision(monkeypatch):
    recorded = []
    monkeypatch.setattr(
        api.incidents, "decide", lambda iid, d: recorded.append(json.loads(json.dumps(d))) or 1
    )
    monkeypatch.setattr(api, "_incident", lambda iid: {"approval": REQUEST, "status": "awaiting_approval"})
    monkeypatch.setattr(
        api.drone, "request_mission", lambda iid, op: (_ for _ in ()).throw(drone.DroneError("busy", 409))
    )
    body = {"decision": "approve", "officer": "o", "flight": {"mission_id": "forged"}}
    r = TestClient(api.app).post("/api/incidents/INC-1/decision", json=body)
    assert r.status_code == 202 and recorded[0]["flight"] == {"error": "busy"}  # the client cannot set it
    # a launched mission carries timestamps; the decision keeps only its id, and stays valid JSON
    mission = {"mission_id": "M-1", "state": "requested", "created_at": datetime.now(UTC)}
    monkeypatch.setattr(api.drone, "request_mission", lambda iid, op: mission)
    r = TestClient(api.app).post(
        "/api/incidents/INC-1/decision", json={"decision": "approve", "officer": "o"}
    )
    assert r.status_code == 202 and recorded[1]["flight"] == {"mission_id": "M-1"}
    assert r.json()["flight"]["mission_id"] == "M-1"


def test_a_decision_that_cannot_be_stored_lands_the_flight_it_launched(monkeypatch):
    landed = []

    def broken(iid, d):
        raise RuntimeError("database down")

    monkeypatch.setattr(api.incidents, "decide", broken)
    monkeypatch.setattr(api, "_incident", lambda iid: {"approval": REQUEST, "status": "awaiting_approval"})
    monkeypatch.setattr(api.drone, "request_mission", lambda iid, op: {"mission_id": "M-1"})
    monkeypatch.setattr(api.drone, "land", lambda op, drone_id=None: landed.append(op) or {})
    c = TestClient(api.app, raise_server_exceptions=False)
    r = c.post("/api/incidents/INC-1/decision", json={"decision": "approve", "officer": "o"})
    assert r.status_code == 500 and landed == ["o"]


def test_the_system_alone_records_timeouts(monkeypatch):
    r = client(monkeypatch).post(
        "/api/incidents/INC-1/decision", json={"decision": "timeout", "officer": "o"}
    )
    assert r.status_code == 422


def test_a_blank_officer_or_question_is_refused(monkeypatch):
    c = client(monkeypatch)
    r = c.post("/api/incidents/INC-1/decision", json={"decision": "approve", "officer": "   "})
    assert r.status_code == 422
    assert c.post("/api/chat", json={"question": "  \n "}).status_code == 422
    assert c.post("/api/drone/missions", json={"incident_id": "INC-1", "operator": " "}).status_code == 422


def test_every_decision_path_launches_the_flight_the_same_way(monkeypatch):
    # the scenario replay decides in-process with a plain dict (no "actions" key = all approved);
    # it must fly exactly when the console would, or "approved" would not mean "flying"
    flights = []
    monkeypatch.setattr(
        drone, "request_mission", lambda iid, op: flights.append((iid, op)) or {"mission_id": "M-2"}
    )
    approval = {"actions": [{"index": 3, "kind": "drone_verification"}, {"index": 1, "kind": "diversion"}]}
    officer = "COC duty officer (demo)"
    assert drone.launch_on_approval("INC-2", approval, {"decision": "approve", "officer": officer}) == {
        "mission_id": "M-2"
    }
    assert (
        drone.launch_on_approval(
            "INC-2", approval, {"decision": "approve", "officer": officer, "actions": [1]}
        )
        is None
    )
    assert drone.launch_on_approval("INC-2", approval, {"decision": "reject", "officer": officer}) is None
    assert drone.launch_on_approval("INC-2", {}, {"decision": "approve", "officer": officer}) is None
    assert flights == [("INC-2", officer)]
