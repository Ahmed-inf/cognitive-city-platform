"""nearby_events: everything around the incident, of any type, with distance, direction and owner."""

from datetime import UTC, datetime, timedelta

from cognicity import incidents
from cognicity.agents.tools import InvestigationTools

REF = datetime(2026, 12, 15, 9, 0, tzinfo=UTC)
HERE = (24.7413, 46.6578)
SOUTH_900M = (24.7332, 46.6578)  # about 900 m due south


def body(eid, etype, at_s, lat, lon, source_type="camera"):
    return {
        "event_id": eid,
        "source_type": source_type,
        "source_id": f"{source_type}-1",
        "event_type": etype,
        "timestamp": (REF + timedelta(seconds=at_s)).isoformat(),
        "location": {"lat": lat, "lon": lon},
        "description": f"{etype} report",
    }


def test_nearby_events_sees_other_incidents_and_any_trigger_type(monkeypatch):
    evs = [
        body("own", "citizen_report", 0, *HERE, "citizen"),
        body("flow", "traffic_flow", -60, *SOUTH_900M),  # context: read by traffic_flow, not here
        body("rear-end", "collision_suspected", -120, *SOUTH_900M),
        body("stall", "stopped_vehicle", -400, *SOUTH_900M),
    ]
    monkeypatch.setattr(
        incidents,
        "events_near",
        lambda lat, lon, a, b, r, exclude: [e for e in evs if e["event_id"] not in exclude],
    )
    monkeypatch.setattr(incidents, "incident_of", lambda ids: {"rear-end": "INC-0"})
    monkeypatch.setattr(
        incidents,
        "incidents_near",
        lambda lat, lon, a, b, r, exclude: [
            {
                "incident_id": "INC-0",
                "status": "active",
                "type": "multi_vehicle_collision",
                "severity": "High",
                "location_name": "King Fahd Rd south",
                "lat": SOUTH_900M[0],
                "lon": SOUTH_900M[1],
                "distance_m": 900.0,
                "created_at": REF - timedelta(minutes=6),
                "events": 3,
            }
        ],
    )
    out = InvestigationTools(*HERE, REF, {"own"}, "INC-1").nearby_events()
    assert [e["event_id"] for e in out["events"]] == ["rear-end", "stall"]  # own and context left out
    rear = out["events"][0]
    assert (
        rear["incident_id"] == "INC-0" and rear["direction"] == "south" and 850 <= rear["distance_m"] <= 950
    )
    assert out["events"][1]["incident_id"] is None
    other = out["other_incidents"][0]
    assert other["incident_id"] == "INC-0" and other["opened_seconds_before_incident"] == 360


def test_nearby_events_says_when_nothing_is_around(monkeypatch):
    monkeypatch.setattr(incidents, "events_near", lambda *a: [])
    monkeypatch.setattr(incidents, "incident_of", lambda ids: {})
    monkeypatch.setattr(incidents, "incidents_near", lambda *a: [])
    out = InvestigationTools(*HERE, REF, set(), "INC-1").nearby_events(radius_m=99999, minutes=0)
    assert out == {"result": "nothing else within 3000 m in the last 1 minutes"}
