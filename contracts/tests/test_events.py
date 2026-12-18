import pytest
from pydantic import ValidationError

from contracts import CityEvent, EventType, is_trigger, topic_for


def make(**kw) -> CityEvent:
    base = {
        "source_type": "dispatch",
        "source_id": "cad-911",
        "event_type": "dispatch_call",
        "location": {"lat": 24.74, "lon": 46.65},
        "description": "Two cars crashed, one driver not moving",
    }
    return CityEvent(**(base | kw))


def test_round_trip_json():
    ev = make()
    assert CityEvent.model_validate_json(ev.model_dump_json()) == ev


def test_topic_and_trigger():
    ev = make()
    assert topic_for(ev) == "city/events/dispatch/cad-911"
    assert is_trigger(ev.event_type)
    assert not is_trigger(EventType.TRAFFIC_FLOW)


@pytest.mark.parametrize(
    "bad", [{"event_type": "alien_landing"}, {"confidence": 1.5}, {"location": {"lat": 99, "lon": 0}}]
)
def test_rejects_invalid(bad):
    with pytest.raises(ValidationError):
        make(**bad)
