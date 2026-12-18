"""Rule tests on synthetic tracks: no video, no NPU, runs anywhere (CI)."""

import numpy as np

from contracts import EventType
from edge_node.config import CameraConfig
from edge_node.rules import RuleEngine
from edge_node.tracking import Track

FPS = 25.0
CAR = 2


def cam(**kw) -> CameraConfig:
    return CameraConfig("cam-test", "INT-A", "Test", 24.7, 46.6, **kw)


def advance(track: Track, t: float, x: float, y: float, h: float = 40.0) -> Track:
    track.box = np.array([x - h, y - h / 2, x + h, y + h / 2], np.float32)
    track.last_t = t
    track.hist.append((t, x, y, h))
    return track


def run(engine: RuleEngine, paths: dict[int, callable], seconds: float) -> list:
    tracks = {tid: Track(tid, CAR, np.zeros(4, np.float32), 0.8, 0.0, 0.0) for tid in paths}
    hits = []
    for i in range(int(seconds * FPS)):
        t = i / FPS
        active = [advance(tracks[tid], t, *f(t)) for tid, f in paths.items()]
        hits += engine.step(t, active)
    return hits


def test_moving_car_fires_nothing():
    hits = run(RuleEngine(cam(), 1280, 720), {1: lambda t: (100 + 80 * t, 400)}, 10)
    assert hits == []


def test_car_that_stops_fires_stopped_vehicle_once():
    hits = run(RuleEngine(cam(), 1280, 720), {1: lambda t: (100 + 80 * min(t, 2), 400)}, 12)
    assert [h.event_type for h in hits] == [EventType.STOPPED_VEHICLE]
    assert hits[0].payload["stop_seen_on_camera"] is True
    assert hits[0].payload["pattern_complete"] is False  # one vehicle: the centre asks the VLM


def test_two_cars_braking_into_contact_is_a_collision():
    # boxes are 80 px wide: car 1 ends at x=340 ([300, 380]), car 2 at x=420 ([380, 460]) -> touching
    hits = run(
        RuleEngine(cam(), 1280, 720),
        {1: lambda t: (100 + 120 * min(t, 2), 400), 2: lambda t: (380 + 20 * min(t, 2), 400)},
        12,
    )
    types = [h.event_type for h in hits]
    assert EventType.COLLISION_SUSPECTED in types
    assert EventType.STOPPED_VEHICLE not in types  # suppressed for vehicles already in the collision


def test_vehicle_outside_road_zone_is_ignored():
    road = [(0.0, 0.0), (1.0, 0.0), (1.0, 0.3), (0.0, 0.3)]  # top 30 % of the frame only
    hits = run(RuleEngine(cam(road_zone=road), 1280, 720), {1: lambda t: (100 + 80 * min(t, 2), 600)}, 12)
    assert hits == []
