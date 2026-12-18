"""The DJI dock driver against a simulated dock (DJI Cloud API messages as DJI documents them).
No DJI hardware: these tests check what the driver sends and how it reads the dock's answers."""

import json
import threading
import time
from types import SimpleNamespace

import pytest

import edge_node.dji_dock as dji
from edge_node.dji_dock import DjiDockConfig, DjiDockDriver, distance_m
from edge_node.drone import DroneError, Target

DOCK, AIRCRAFT = "DOCK-SN-1", "AIR-SN-1"
DOCK_AT = (24.7000, 46.7000)
SCENE = Target(24.7090, 46.7000, "INT-X", "a junction about 1 km north")


class SimulatedDock:
    """Stands in for the broker and the dock: answers services, pushes OSD on demand."""

    def __init__(self, refuse: dict[str, int] | None = None, **dock_osd):
        self.refuse = refuse or {}
        self.sent: list[tuple[str, dict]] = []  # (topic kind, message) from the driver
        self.on_connect = self.on_message = None
        self.dock_osd = {
            "drone_in_dock": 1,
            "drone_charge_state": {"state": 0, "capacity_percent": 96},
            "wind_speed": 3.0,
            "rainfall": 0,
            "latitude": DOCK_AT[0],
            "longitude": DOCK_AT[1],
            "height": 650.0,
        } | dock_osd

    # the paho calls the driver makes
    def connect(self, host, port):
        self.on_connect(self, None, None, 0, None)

    def loop_start(self):
        self.push_osd()
        self.deliver(f"thing/product/{DOCK}/state", {"data": {"live_capacity": LIVE_CAPACITY}})

    def subscribe(self, topics):
        self.subscribed = [t for t, _ in topics]

    def publish(self, topic, payload, qos=0):
        msg = json.loads(payload)
        kind = topic.split("/")[3]
        self.sent.append((kind, msg))
        if kind == "services":
            result = self.refuse.get(msg["method"], 0)
            self.deliver(
                f"thing/product/{DOCK}/services_reply",
                {"tid": msg["tid"], "bid": msg["bid"], "method": msg["method"], "data": {"result": result}},
            )

    # the dock side
    def deliver(self, topic, body):
        self.on_message(self, None, SimpleNamespace(topic=topic, payload=json.dumps(body).encode()))

    def push_osd(self, aircraft: dict | None = None):
        self.deliver(f"thing/product/{DOCK}/osd", {"data": self.dock_osd})
        if aircraft is not None:
            self.deliver(f"thing/product/{AIRCRAFT}/osd", {"data": aircraft})

    def event(self, method, data, need_reply=1):
        self.deliver(
            f"thing/product/{DOCK}/events",
            {"tid": "t-ev", "bid": "b-ev", "method": method, "data": {"need_reply": need_reply} | data},
        )

    def services(self) -> list[str]:
        return [m["method"] for kind, m in self.sent if kind == "services"]

    def service(self, method) -> dict:
        return next(m["data"] for kind, m in self.sent if kind == "services" and m["method"] == method)


LIVE_CAPACITY = {
    "available_video_number": 2,
    "coexist_video_number_max": 1,
    "device_list": [
        {
            "sn": DOCK,
            "camera_list": [{"camera_index": "165-0-7", "video_list": [{"video_index": "normal-0"}]}],
        },
        {
            "sn": AIRCRAFT,
            "camera_list": [{"camera_index": "test-0-0", "video_list": [{"video_index": "normal-0"}]}],
        },
    ],
}


def driver(dock: SimulatedDock, **cfg) -> DjiDockDriver:
    settings = {"connect_timeout_s": 1, "reply_timeout_s": 1, "return_timeout_s": 3} | cfg
    d = DjiDockDriver(
        DjiDockConfig(
            dock_sn=DOCK,
            aircraft_sn=AIRCRAFT,
            rtmp_push_url="rtmp://edge.local:1935/live/drone-dock-01",
            **settings,
        ),
        client=dock,
    )
    d.connect()
    return d


def test_take_off_grabs_authority_then_flies_to_a_point_short_of_the_scene():
    dock = SimulatedDock()
    d = driver(dock)
    d.takeoff(SCENE)
    assert dock.services() == ["flight_authority_grab", "takeoff_to_point"]
    t = dock.service("takeoff_to_point")
    point = (t["target_latitude"], t["target_longitude"])
    # KB-03 11.3: 50 m from the scene, on the dock's side, 60 m above the dock's ground
    assert distance_m(*point, SCENE.lat, SCENE.lon) == pytest.approx(50, abs=0.5)
    assert distance_m(*point, *DOCK_AT) == pytest.approx(
        distance_m(*DOCK_AT, SCENE.lat, SCENE.lon) - 50, abs=0.5
    )
    assert t["target_height"] == 710.0
    assert t["rth_mode"] == 1 and t["rc_lost_action"] == 2 and t["commander_flight_mode"] == 1
    assert t["commander_flight_height"] == 80.0 and t["security_takeoff_height"] == 80.0
    assert "simulate_mission" not in t


def test_simulated_mission_is_asked_for_when_configured():
    dock = SimulatedDock()
    driver(dock, simulate=True).takeoff(SCENE)
    assert dock.service("takeoff_to_point")["simulate_mission"] == {
        "is_enable": 1,
        "latitude": DOCK_AT[0],
        "longitude": DOCK_AT[1],
    }


@pytest.mark.parametrize(
    ("osd", "target", "why"),
    [
        ({"wind_speed": 9.0}, SCENE, "32 km/h"),  # KB-03 11.1: 30 km/h
        ({"rainfall": 1}, SCENE, "rain"),
        ({"wind_speed": None}, SCENE, "weather station"),
        ({"drone_in_dock": 0}, SCENE, "not in the dock"),
        ({}, Target(24.7500, 46.7000), "operating radius"),  # ~5.6 km
        ({}, Target(None, None), "no position"),
    ],
)
def test_no_take_off_when_kb03_or_the_permit_says_no(osd, target, why):
    dock = SimulatedDock(**osd)
    d = driver(dock)
    with pytest.raises(DroneError, match=why):
        d.takeoff(target)
    assert dock.services() == []


def test_a_refusal_carries_the_dji_error_code():
    dock = SimulatedDock(refuse={"takeoff_to_point": 314000})
    with pytest.raises(DroneError, match="314000"):
        driver(dock).takeoff(SCENE)


def test_battery_from_the_dock_on_the_ground_and_from_the_aircraft_in_the_air():
    dock = SimulatedDock()
    d = driver(dock)
    assert d.battery() == 96 and d.height_cm() == 0
    dock.dock_osd["drone_in_dock"] = 0
    dock.push_osd(aircraft={"battery": {"capacity_percent": 71}, "elevation": 60.2, "mode_code": 5})
    assert d.battery() == 71 and d.height_cm() == 6020


def test_arrival_follows_the_progress_events_and_events_are_acknowledged():
    dock = SimulatedDock()
    d = driver(dock)
    d.takeoff(SCENE)
    flight_id = dock.service("takeoff_to_point")["flight_id"]
    assert not d.arrived()
    dock.event(
        "takeoff_to_point_progress", {"result": 0, "status": "wayline_progress", "flight_id": flight_id}
    )
    assert not d.arrived()
    dock.event("takeoff_to_point_progress", {"result": 0, "status": "wayline_ok", "flight_id": flight_id})
    assert d.arrived()
    assert [m["method"] for kind, m in dock.sent if kind == "events_reply"] == [
        "takeoff_to_point_progress"
    ] * 2


def test_a_failed_flight_to_the_scene_raises():
    dock = SimulatedDock()
    d = driver(dock)
    d.takeoff(SCENE)
    dock.event("takeoff_to_point_progress", {"result": 386535, "status": "wayline_failed"})
    with pytest.raises(DroneError, match="wayline_failed"):
        d.arrived()


def test_video_streams_the_aircraft_camera_listed_by_the_dock(monkeypatch):
    opened = []
    monkeypatch.setattr(
        dji,
        "LiveStream",
        lambda url, label, **kw: opened.append(url) or SimpleNamespace(age_s=0.1, release=lambda: None),
    )
    dock = SimulatedDock()
    d = driver(dock)
    d.start_video()
    push = dock.service("live_start_push")
    assert push == {
        "url_type": 1,
        "url": "rtmp://edge.local:1935/live/drone-dock-01",
        "video_id": f"{AIRCRAFT}/test-0-0/normal-0",
        "video_quality": 3,
    }
    assert opened == ["rtmp://edge.local:1935/live/drone-dock-01"] and d.video_age_s() == 0.1
    d.stop_video()
    assert dock.service("live_stop_push") == {"video_id": f"{AIRCRAFT}/test-0-0/normal-0"}


def test_land_returns_home_and_waits_until_the_aircraft_is_in_the_dock():
    dock = SimulatedDock(drone_in_dock=0)
    d = driver(dock)
    dock.push_osd(aircraft={"mode_code": 9})  # returning

    def back_home():
        time.sleep(0.3)
        dock.dock_osd["drone_in_dock"] = 1
        dock.push_osd(aircraft={"mode_code": 0})

    threading.Thread(target=back_home).start()
    t0 = time.monotonic()
    d.land()
    assert dock.services() == ["return_home"]
    assert 0.2 < time.monotonic() - t0 < 2.5


def test_land_gives_up_loudly_if_the_aircraft_does_not_come_back():
    dock = SimulatedDock(drone_in_dock=0)
    d = driver(dock, return_timeout_s=0.5)
    with pytest.raises(DroneError, match="not back in the dock"):
        d.land()


def test_the_dock_must_be_reporting_to_connect():
    class Silent(SimulatedDock):
        def loop_start(self):
            pass

    with pytest.raises(DroneError, match="not reporting"):
        driver(Silent())


def test_heights_below_the_standing_authorisation_are_refused():
    with pytest.raises(ValueError, match="KB-03 10.2"):
        DjiDockConfig(
            dock_sn=DOCK, aircraft_sn=AIRCRAFT, rtmp_push_url="rtmp://x/live/y", observe_height_m=40
        )
