"""The drone bridge's safety rules (KB-03 4.x), with a fake drone and fast timers."""

import threading
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from contracts import CityEvent, DroneCommand, GeoPoint
from edge_node.config import CameraConfig
from edge_node.drone import DroneBridge, DroneError, Limits, TelloDriver

FINAL = {"landed", "aborted", "failed"}


class FakeDriver:
    mode = "live"
    aircraft = "fake drone"

    def __init__(self, battery=90, video_age=0.0, fail_on=None, video_before_takeoff=True, arrive_after=0):
        self.calls: list[str] = []
        self._battery, self._video_age, self.fail_on = battery, video_age, fail_on
        self.video_before_takeoff, self.arrive_after, self.target = video_before_takeoff, arrive_after, None

    def _do(self, name):
        self.calls.append(name)
        if self.fail_on == name:
            raise DroneError(f"{name} failed")

    def connect(self):
        self._do("connect")

    def battery(self):
        return self._battery

    def height_cm(self):
        return 120

    def start_video(self, location_id=None):
        self._do("start_video")
        self.location_id = location_id
        return object()

    def video_age_s(self):
        return self._video_age

    def takeoff(self, target):
        self.target = target
        self._do("takeoff")

    def arrived(self):
        self.arrive_after -= 1
        return self.arrive_after < 0

    def rise(self, cm):
        self._do("rise")

    def hold(self):
        pass

    def land(self):
        self._do("land")

    def stop_video(self):
        self.calls.append("stop_video")


def fake_pipeline(verdict_after: float | None = 0.1):
    def run(*, cam, source, where, extra, stop, on_event, run_name):
        t0 = time.monotonic()
        sent = False
        while not stop.is_set():
            if verdict_after is not None and not sent and time.monotonic() - t0 > verdict_after:
                on_event(
                    CityEvent(
                        source_type="drone",
                        source_id="drone-tello-01",
                        event_type="drone_verification",
                        location=GeoPoint(lat=where["lat"], lon=where["lon"]),
                        description="Drone sees 1 person(s), 2 vehicle(s), 2 stopped",
                        payload=extra,
                    )
                )
                sent = True
            time.sleep(0.02)
        return {}

    return run


def bridge(driver, limits=None, verdict_after=0.1):
    statuses = []
    cam = CameraConfig(
        camera_id="drone-tello-01", location_id="INT-A", location_name="A", lat=24.74, lon=46.65
    )
    b = DroneBridge(
        "drone-tello-01",
        driver,
        cam,
        fake_pipeline(verdict_after),
        statuses.append,
        feed_url="http://localhost:8091/feeds/drone-tello-01.mjpg",
        limits=limits or Limits(max_flight_s=0.8, status_every_s=0.05, idle_every_s=60, observe_s=0.0),
    )
    return b, statuses


def verify(sent_at=None) -> DroneCommand:
    return DroneCommand(
        cmd="verify",
        mission_id="M-test",
        incident_id="INC-1",
        lat=24.74,
        lon=46.65,
        location_id="INT-B",
        requested_by="op",
        **({"sent_at": sent_at} if sent_at else {}),
    )


def final_status(statuses, timeout=5.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        done = [s for s in statuses if s.mission_id == "M-test" and s.state in FINAL]
        if done:
            return done[-1]
        time.sleep(0.02)
    pytest.fail(f"mission did not finish; states: {[s.state for s in statuses]}")


def test_normal_flight_lands_at_the_time_limit_and_reports_the_verdict():
    d = FakeDriver()
    b, st = bridge(d)
    b.handle(verify())
    end = final_status(st)
    assert end.state == "landed"
    assert "flight limit" in end.message
    assert end.verdict_event_id and end.verdict_event_id.startswith("evt-")
    assert d.calls[:4] == ["connect", "start_video", "takeoff", "rise"]
    assert d.location_id == "INT-B"  # the driver knows where the mission is (replay picks that view)
    assert "land" in d.calls
    states = [s.state for s in st if s.mission_id == "M-test"]
    assert states.index("taking_off") < states.index("on_scene") < states.index("landing")


def test_land_now_preempts_the_flight():
    d = FakeDriver()
    b, st = bridge(d, Limits(max_flight_s=30, status_every_s=0.05, idle_every_s=60, observe_s=0.0))
    b.handle(verify())
    deadline = time.time() + 3
    while not any(s.state == "on_scene" for s in st) and time.time() < deadline:
        time.sleep(0.02)
    t0 = time.monotonic()
    b.handle(DroneCommand(cmd="land", requested_by="op"))
    end = final_status(st)
    assert end.state == "aborted" and "land" in end.message
    assert time.monotonic() - t0 < 2.0
    assert "land" in d.calls


def test_no_takeoff_on_low_battery():
    d = FakeDriver(battery=20)
    b, st = bridge(d)
    b.handle(verify())
    end = final_status(st)
    assert end.state == "aborted" and "battery" in end.message
    assert "takeoff" not in d.calls and "land" not in d.calls


def test_no_takeoff_when_the_battery_level_is_unknown():
    d = FakeDriver(battery=None)
    b, st = bridge(d)
    b.handle(verify())
    end = final_status(st)
    assert end.state == "aborted" and "battery level unknown" in end.message
    assert "takeoff" not in d.calls


def test_an_outdoor_drone_flies_to_the_scene_before_its_video_and_verdict():
    d = FakeDriver(video_before_takeoff=False, arrive_after=5)
    b, st = bridge(d, Limits(max_flight_s=3, status_every_s=0.05, idle_every_s=60, observe_s=0.0))
    b.handle(verify())
    end = final_status(st)
    states = [s.state for s in st if s.mission_id == "M-test"]
    assert states.index("en_route") < states.index("on_scene")
    assert d.calls.index("takeoff") < d.calls.index("start_video")
    assert (d.target.lat, d.target.lon, d.target.location_id) == (24.74, 46.65, "INT-B")
    assert end.state == "landed" and end.verdict_event_id
    assert all(s.aircraft == "fake drone" for s in st)


def test_land_now_on_the_way_to_the_scene_ends_the_flight():
    d = FakeDriver(video_before_takeoff=False, arrive_after=10**6)
    b, st = bridge(d, Limits(max_flight_s=30, status_every_s=0.05, idle_every_s=60, observe_s=0.0))
    b.handle(verify())
    deadline = time.time() + 3
    while time.time() < deadline and not any(s.state == "en_route" for s in st):
        time.sleep(0.02)
    b.handle(DroneCommand(cmd="land", requested_by="op"))
    end = final_status(st)
    assert end.state == "aborted" and "land" in end.message
    assert "land" in d.calls and "start_video" not in d.calls


def test_lost_video_link_lands_the_drone():
    d = FakeDriver(video_age=999)
    b, st = bridge(d, Limits(max_flight_s=30, status_every_s=0.05, idle_every_s=60, observe_s=0.0))
    b.handle(verify())
    end = final_status(st)
    assert end.state == "aborted" and "video link" in end.message
    assert "land" in d.calls


def test_stale_command_is_refused():
    d = FakeDriver()
    b, st = bridge(d)
    b.handle(verify(sent_at=datetime.now(UTC) - timedelta(seconds=90)))
    end = final_status(st)
    assert end.state == "failed" and "old" in end.message
    assert d.calls == []


def test_second_request_while_flying_is_refused():
    d = FakeDriver()
    b, st = bridge(d, Limits(max_flight_s=1.0, status_every_s=0.05, idle_every_s=60, observe_s=0.0))
    b.handle(verify())
    other = verify().model_copy(update={"mission_id": "M-other"})
    time.sleep(0.1)
    b.handle(other)
    refused = [s for s in st if s.mission_id == "M-other"]
    assert refused and refused[-1].state == "failed" and "already flying" in refused[-1].message
    assert final_status(st).state == "landed"


def test_error_in_flight_still_lands():
    d = FakeDriver(fail_on="rise")
    b, st = bridge(d)
    b.handle(verify())
    end = final_status(st)
    assert end.state == "aborted" and "rise failed" in end.message
    assert "land" in d.calls


def test_no_verdict_is_reported_as_inconclusive():
    d = FakeDriver()
    b, st = bridge(d, verdict_after=None)
    b.handle(verify())
    end = final_status(st)
    assert end.state == "landed" and end.verdict_event_id is None
    assert "inconclusive" in end.message


def test_close_lands_an_active_flight():
    d = FakeDriver()
    b, st = bridge(d, Limits(max_flight_s=30, status_every_s=0.05, idle_every_s=60, observe_s=0.0))
    b.handle(verify())
    time.sleep(0.3)
    threading.Thread(target=b.close, daemon=True).start()
    assert final_status(st).state == "aborted"
    assert "land" in d.calls


def test_replay_battery_drains_in_the_air_and_charges_on_the_ground(tmp_path):
    from edge_node.drone import ReplayDriver

    clip = tmp_path / "c.mp4"
    clip.write_bytes(b"")
    now = [0.0]
    d = ReplayDriver(clip, speed=1000.0, clock=lambda: now[0])
    now[0] = 600.0  # ten minutes idle on the ground: still full
    assert d.battery() == 100
    d.takeoff()
    now[0] += 0.06  # 60 s of flight at speed 1000
    assert d.battery() == 90
    d.land()
    now[0] += 0.015  # 15 s on the ground recharges 5 %
    assert d.battery() == 95


def test_a_file_opencv_cannot_read_is_an_ordinary_error_not_a_thread_killer(tmp_path):
    from edge_node.sources import SourceError, VideoSource

    bad = tmp_path / "not_a_video.mp4"
    bad.write_text("hello")
    with pytest.raises(SourceError):  # SystemExit here used to end the upload worker silently
        VideoSource(str(bad))


def test_replay_shows_the_recorded_view_of_the_location_the_drone_was_sent_to(tmp_path):
    # a flight to a quiet junction must not replay the crash scene recorded at another one
    from edge_node.cli import replay_clips
    from edge_node.drone import ReplayDriver

    for name in ("crash.mp4", "quiet.mp4"):
        (tmp_path / name).write_bytes(b"")
    city = tmp_path / "city.json"
    city.write_text('{"drone": {"replay_clips": {"_note": "x", "INT-B": "quiet.mp4"}}}', encoding="utf-8")
    d = ReplayDriver(tmp_path / "crash.mp4", by_location=replay_clips(city, tmp_path / "crash.mp4"))
    d.connect()
    opened = []
    import edge_node.drone as drone_mod

    class Src:
        def __init__(self, path, loop):
            opened.append(Path(path).name)

    real, drone_mod.VideoSource = drone_mod.VideoSource, Src
    try:
        d.start_video("INT-B")
        d.start_video("INT-A")
        d.start_video(None)
    finally:
        drone_mod.VideoSource = real
    assert opened == ["quiet.mp4", "crash.mp4", "crash.mp4"]


# --- the Tello driver wakes the drone itself (the drone answers only its first "command" port)


class ScriptedTello(TelloDriver):
    """A TelloDriver whose `send` is scripted: no sockets, records what it would have sent."""

    def __init__(self, awake: bool, bat: str = "64"):
        super().__init__()
        self.awake, self.bat, self.sent = awake, bat, []

    def send(self, cmd, timeout_s=None, expect="ok"):
        self.sent.append(cmd)
        if not self.awake:
            raise DroneError("no answer to 'command'")
        if cmd == "command":  # state packets start after "command"
            self._state, self._state_at = {"bat": self.bat, "tof": "10"}, time.monotonic()
        return "ok" if cmd == "command" else self.bat


def test_tello_battery_wakes_the_drone_first_when_no_state_arrives():
    d = ScriptedTello(awake=True)
    assert d.battery() == 64
    assert d.sent == ["command"]  # woken from the driver's own socket, then read from its state


def test_tello_battery_is_unknown_and_quick_when_the_drone_does_not_answer():
    d = ScriptedTello(awake=False)
    assert d.battery() is None
    assert d.sent == ["command"]  # no second question to a drone that is off


def test_tello_battery_does_not_resend_command_while_state_packets_arrive():
    d = ScriptedTello(awake=True)
    d._state, d._state_at = {"bat": "58"}, time.monotonic()
    assert d.battery() == 58
    assert d.sent == []
