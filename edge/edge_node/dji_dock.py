"""DJI Dock driver: a city drone flown through DJI Cloud API (dock-to-cloud, MQTT).

Written to DJI's published Cloud API for a DJI Dock 2 with a Matrice 3D/3TD. NOT FLOWN YET:
there is no DJI hardware here, so every message below follows the documentation and has only
been checked against a simulated dock (edge/tests/test_dji_dock.py). Before the first real
flight: bind the dock to this platform's MQTT broker (Cloud API "third-party cloud"), check the
fields against the dock's firmware, and fly first with `simulate=True` (DJI's simulated mission:
the dock runs the whole flight without the aircraft leaving it).

Why the dock: DJI Cloud API flies an aircraft from a ground system only through a dock. A
hand-flown enterprise drone (e.g. a Mavic 3 Enterprise on its remote controller) reports
telemetry and video to a cloud, but its pilot flies it.

The dock is the gateway; the aircraft is its sub-device. Topics, thing/product/<sn>/...:
    services        down  <dock>      flight_authority_grab, takeoff_to_point, return_home,
                                       live_start_push, live_stop_push
    services_reply  up    <dock>      data.result: 0 = accepted, anything else is a DJI error code
    events          up    <dock>      takeoff_to_point_progress, return_home_info; answered on
                                       events_reply when data.need_reply = 1
    osd             up    <dock>      drone_in_dock, drone_charge_state, wind_speed (m/s),
                                       rainfall, latitude, longitude, height (ellipsoid, m)
                    up    <aircraft>  battery.capacity_percent, elevation, mode_code
    state           up    <dock>      live_capacity: the cameras that can stream

What the bridge's calls mean for a docked drone:
    connect      the dock's OSD must be arriving (online, and bound to this broker)
    battery      the aircraft's own report in the air; the dock's charge report on the ground
    takeoff      checks first: the aircraft is in the dock, the dock's weather station allows it
                 (KB-03 11.1), the scene is inside the permitted operating radius. Then
                 flight_authority_grab and takeoff_to_point to an observation point `standoff_m`
                 short of the incident on the dock's side, `observe_height_m` above the dock's
                 ground (KB-03 10.2, 11.3: 60 m or higher, 50 m from responders). Returns once
                 the dock accepts; the bridge reports "en route" until arrival.
    arrived      takeoff_to_point_progress reports the point reached; failed or cancelled raises
    start_video  live_start_push (RTMP to the edge's media server), read back like any stream
    hold         nothing to send: the aircraft holds at the point by itself
    land         return_home (outdoor units return home, KB-03 11.2, 11.5), then waits until the
                 dock reports the aircraft inside and at rest

Known simplification: the observation height is set relative to the dock's ground, so a scene
higher than the dock is overflown lower than `observe_height_m`. Add terrain heights before
siting a dock below the area it covers.
"""

import contextlib
import json
import logging
import math
import threading
import time
import uuid
from dataclasses import dataclass
from urllib.parse import urlparse

from edge_node.drone import DroneError, Target
from edge_node.sources import LiveStream

log = logging.getLogger("edge.dji")

AT_REST = {0, 14}  # aircraft mode_code: 0 Standby, 14 Not connected (powered off in the dock)
FLIGHT_FAILED = {"wayline_failed", "wayline_cancel"}
# takeoff_to_point_progress statuses: task_ready, wayline_progress, wayline_ok, wayline_failed,
# wayline_cancel, task_finish. Read here as "at the point": wayline_ok and task_finish.
# Check this on the first simulated mission.
AT_POINT = {"wayline_ok", "task_finish"}


@dataclass
class DjiDockConfig:
    dock_sn: str
    aircraft_sn: str
    rtmp_push_url: (
        str  # where the dock pushes live video: the edge's media server, rtmp://host:1935/live/<id>
    )
    stream_read_url: str | None = None  # where the edge reads it back (default: rtmp_push_url)
    video_id: str | None = None  # "<aircraft_sn>/<camera_index>/<video_index>"; default: from live_capacity
    mqtt_url: str = "mqtt://localhost:1883"  # the broker the dock is bound to
    aircraft: str = "DJI Matrice 3D (Dock 2)"
    observe_height_m: float = 60.0  # KB-03 10.2, 11.3: standing authorisation at 60 m or higher
    cruise_height_m: float = 80.0  # climb to this, then fly to the point (DJI minimum: 20 m)
    rth_height_m: int = 100
    standoff_m: float = 50.0  # KB-03 11.3: 50 m horizontally from responders
    max_range_m: float = 3000.0  # the operating radius in the flight permit
    max_speed_ms: int = 12  # DJI: 1 to 15 m/s
    max_wind_ms: float = 30 / 3.6  # KB-03 11.1: no flight above 30 km/h mean wind
    simulate: bool = False  # DJI simulated mission: the aircraft does not leave the dock
    osd_stale_s: float = 10.0  # the dock and aircraft push OSD about every 2 s
    connect_timeout_s: float = 10.0
    reply_timeout_s: float = 10.0
    return_timeout_s: float = 900.0

    def __post_init__(self) -> None:
        if self.observe_height_m < 60:
            raise ValueError("observe_height_m below 60 m is outside the standing authorisation (KB-03 10.2)")
        if not 20 <= self.cruise_height_m <= 1500:
            raise ValueError("cruise_height_m must be 20 to 1500 m (DJI takeoff_to_point)")
        if not 1 <= self.max_speed_ms <= 15:
            raise ValueError("max_speed_ms must be 1 to 15 m/s (DJI takeoff_to_point)")


class DjiDockDriver:
    mode = "live"
    video_before_takeoff = False  # the aircraft's camera streams once it is out of the dock

    def __init__(self, cfg: DjiDockConfig, client=None):
        self.cfg = cfg
        self.aircraft = cfg.aircraft
        self._lock = threading.Lock()
        self._replies: dict[str, dict] = {}
        self._reply_cv = threading.Condition()
        self._dock: dict = {}  # dock OSD, merged: the dock sends its properties in parts
        self._air: dict = {}
        self._dock_at = self._air_at = 0.0
        self._live_capacity: dict = {}
        self._flight_id: str | None = None
        self._progress: dict | None = None
        self._video: LiveStream | None = None
        self._video_id: str | None = None
        self._client = client or self._new_client()
        self._client.on_connect, self._client.on_message = self._on_connect, self._on_message
        self._started = False

    # --- MQTT
    def _new_client(self):
        import paho.mqtt.client as mqtt

        c = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2,
            client_id=f"cognicity-dji-{self.cfg.dock_sn}",
            protocol=mqtt.MQTTv5,
        )
        u = urlparse(self.cfg.mqtt_url)
        if u.username:
            c.username_pw_set(u.username, u.password)
        if u.scheme == "mqtts":
            c.tls_set()
        c.reconnect_delay_set(min_delay=1, max_delay=10)
        return c

    def _topic(self, sn: str, kind: str) -> str:
        return f"thing/product/{sn}/{kind}"

    def _on_connect(self, client, _userdata, _flags, _reason, _props=None):
        dock = self.cfg.dock_sn
        client.subscribe(
            [(self._topic(dock, k), 1) for k in ("osd", "state", "services_reply", "events")]
            + [(self._topic(self.cfg.aircraft_sn, "osd"), 0)]
        )

    def _on_message(self, _client, _userdata, msg):
        try:
            body = json.loads(msg.payload)
        except ValueError:
            log.warning("unreadable message on %s", msg.topic)
            return
        parts = msg.topic.split("/")
        if len(parts) < 4:
            return
        sn, kind, data = parts[2], parts[3], body.get("data") or {}
        now = time.monotonic()
        if kind == "osd":
            with self._lock:
                if sn == self.cfg.dock_sn:
                    self._dock.update(data)
                    self._dock_at = now
                elif sn == self.cfg.aircraft_sn:
                    self._air.update(data)
                    self._air_at = now
        elif kind == "state" and "live_capacity" in data:
            with self._lock:
                self._live_capacity = data["live_capacity"] or {}
        elif kind == "services_reply":
            with self._reply_cv:
                self._replies[body.get("tid", "")] = body
                self._reply_cv.notify_all()
        elif kind == "events":
            self._on_event(body, data)

    def _on_event(self, body: dict, data: dict) -> None:
        method = body.get("method")
        if data.get("need_reply") == 1:
            self._publish(
                "events_reply",
                {
                    "tid": body.get("tid"),
                    "bid": body.get("bid"),
                    "timestamp": _ms(),
                    "method": method,
                    "data": {"result": 0},
                },
            )
        info = data.get("output") if isinstance(data.get("output"), dict) else data
        if method == "takeoff_to_point_progress":
            with self._lock:
                if self._flight_id and info.get("flight_id") in (None, self._flight_id):
                    self._progress = info
            log.info(
                "flight to the scene: %s, %s m to go", info.get("status"), info.get("remaining_distance")
            )
        elif method == "return_home_info":
            log.info("returning to the dock %s", info.get("home_dock_sn") or self.cfg.dock_sn)

    def _publish(self, kind: str, msg: dict) -> None:
        self._client.publish(self._topic(self.cfg.dock_sn, kind), json.dumps(msg), qos=1)

    def _call(self, method: str, data: dict | None = None, timeout_s: float | None = None) -> dict:
        """One Cloud API service: request on services, wait for the reply with the same tid."""
        tid = str(uuid.uuid4())
        timeout_s = timeout_s or self.cfg.reply_timeout_s
        self._publish(
            "services",
            {"tid": tid, "bid": str(uuid.uuid4()), "timestamp": _ms(), "method": method, "data": data or {}},
        )
        with self._reply_cv:
            self._reply_cv.wait_for(lambda: tid in self._replies, timeout_s)
            reply = self._replies.pop(tid, None)
        if reply is None:
            raise DroneError(f"no answer from the dock to {method} in {timeout_s:.0f} s")
        out = reply.get("data") or {}
        if out.get("result") != 0:
            raise DroneError(f"the dock refused {method} (DJI error {out.get('result')})")
        return out

    # --- what the bridge reads
    def _fresh(self, at: float) -> bool:
        return time.monotonic() - at < self.cfg.osd_stale_s

    def _in_dock(self) -> bool:
        with self._lock:
            return self._fresh(self._dock_at) and self._dock.get("drone_in_dock") == 1

    def connect(self) -> None:
        if not self._started:
            u = urlparse(self.cfg.mqtt_url)
            port = u.port or (8883 if u.scheme == "mqtts" else 1883)
            self._client.connect(u.hostname or "localhost", port)
            self._client.loop_start()
            self._started = True
        deadline = time.monotonic() + self.cfg.connect_timeout_s
        while time.monotonic() < deadline:
            with self._lock:
                if self._fresh(self._dock_at):
                    return
            time.sleep(0.1)
        raise DroneError(f"dock {self.cfg.dock_sn} is not reporting: offline, or not bound to this broker")

    def battery(self) -> int | None:
        with self._lock:
            value = None
            if self._fresh(self._air_at):
                value = (self._air.get("battery") or {}).get("capacity_percent")
            if value is None and self._fresh(self._dock_at) and self._dock.get("drone_in_dock") == 1:
                value = (self._dock.get("drone_charge_state") or {}).get("capacity_percent")
        return int(value) if isinstance(value, int | float) and 0 <= value <= 100 else None

    def height_cm(self) -> int | None:
        with self._lock:
            elevation = self._air.get("elevation") if self._fresh(self._air_at) else None
        if isinstance(elevation, int | float):
            return round(
                elevation * 100
            )  # height above the take-off point; DJI's table lists no unit (metres)
        return 0 if self._in_dock() else None

    # --- a flight
    def takeoff(self, target: Target) -> None:
        if target.lat is None or target.lon is None:
            raise DroneError("the incident has no position: an outdoor flight needs one")
        with self._lock:
            fresh, dock = self._fresh(self._dock_at), dict(self._dock)
        if not fresh:
            raise DroneError("the dock stopped reporting")
        if dock.get("drone_in_dock") != 1:
            raise DroneError("the aircraft is not in the dock")
        wind, rain = dock.get("wind_speed"), dock.get("rainfall")
        if wind is None or rain is None:
            raise DroneError("the dock's weather station is not reporting: no take-off (KB-03 11.1)")
        if wind > self.cfg.max_wind_ms:
            raise DroneError(f"wind {wind * 3.6:.0f} km/h at the dock: above 30 km/h (KB-03 11.1)")
        if rain >= 1:
            raise DroneError("rain at the dock: no outdoor flight (KB-03 11.1)")
        lat, lon, ground = dock.get("latitude"), dock.get("longitude"), dock.get("height")
        if lat is None or lon is None or ground is None:
            raise DroneError("the dock has not reported its position")
        dist = distance_m(lat, lon, target.lat, target.lon)
        if dist > self.cfg.max_range_m:
            raise DroneError(
                f"the scene is {dist / 1000:.1f} km from the dock: outside the permitted "
                f"{self.cfg.max_range_m / 1000:.1f} km operating radius"
            )
        point_lat, point_lon = towards(target.lat, target.lon, lat, lon, self.cfg.standoff_m)

        self._call("flight_authority_grab")
        flight_id = str(uuid.uuid4())
        with self._lock:
            self._flight_id, self._progress = flight_id, None
        data = {
            "flight_id": flight_id,
            "target_latitude": point_lat,
            "target_longitude": point_lon,
            "target_height": round(ground + self.cfg.observe_height_m, 1),  # ellipsoid height, m
            "security_takeoff_height": self.cfg.cruise_height_m,
            "rth_mode": 1,  # preset altitude: the only mode the dock supports
            "rth_altitude": self.cfg.rth_height_m,
            "rc_lost_action": 2,  # link lost: return home
            "commander_mode_lost_action": 1,  # link lost: leave the to-point flight, normal lost-link behaviour
            "commander_flight_mode": 1,  # fly at the preset height
            "commander_flight_height": self.cfg.cruise_height_m,
            "max_speed": self.cfg.max_speed_ms,
        }
        if self.cfg.simulate:
            data["simulate_mission"] = {"is_enable": 1, "latitude": lat, "longitude": lon}
        self._call("takeoff_to_point", data)
        log.info(
            "take-off accepted: %s, %.0f m from the dock, to a point %.0f m short of the scene at %.0f m",
            flight_id,
            dist,
            self.cfg.standoff_m,
            self.cfg.observe_height_m,
        )

    def rise(self, cm: int) -> None:
        pass  # the height is part of takeoff_to_point

    def arrived(self) -> bool:
        with self._lock:
            progress = self._progress
        if not progress:
            return False
        status = progress.get("status")
        if status in FLIGHT_FAILED:
            raise DroneError(
                f"the flight to the scene stopped: {status} (DJI result {progress.get('result')})"
            )
        return status in AT_POINT

    def hold(self) -> None:
        pass  # at the point the aircraft hovers by itself; no stick commands are sent

    def start_video(self, location_id: str | None = None) -> LiveStream:
        video_id = self.cfg.video_id or self._aircraft_video_id()
        self._call(
            "live_start_push",
            {
                "url_type": 1,
                "url": self.cfg.rtmp_push_url,
                "video_id": video_id,
                "video_quality": 3,
            },  # RTMP, HD
        )
        self._video_id = video_id
        self._video = LiveStream(
            self.cfg.stream_read_url or self.cfg.rtmp_push_url,
            f"the dock's stream {video_id}",
            first_frame_timeout_s=20,
            hint="is the edge's media server running?",
        )
        return self._video

    def _aircraft_video_id(self) -> str:
        with self._lock:
            devices = list(self._live_capacity.get("device_list") or [])
        for dev in devices:
            if dev.get("sn") != self.cfg.aircraft_sn:
                continue
            for cam in dev.get("camera_list") or []:
                for video in cam.get("video_list") or []:
                    return f"{dev['sn']}/{cam['camera_index']}/{video['video_index']}"
        raise DroneError("the dock lists no aircraft camera that can stream (live_capacity); set video_id")

    def video_age_s(self) -> float:
        return self._video.age_s if self._video else float("inf")

    def land(self) -> None:
        """Return to the dock and wait until the aircraft is inside and at rest."""
        try:
            self._call("return_home")
        except DroneError:
            if self._in_dock():
                log.info("return_home refused while the aircraft is still in the dock: nothing to bring back")
                return
            raise
        deadline = time.monotonic() + self.cfg.return_timeout_s
        while time.monotonic() < deadline:
            with self._lock:
                mode = self._air.get("mode_code") if self._fresh(self._air_at) else 14
            if self._in_dock() and mode in AT_REST:
                return
            time.sleep(1.0)
        raise DroneError(f"the aircraft is not back in the dock after {self.cfg.return_timeout_s:.0f} s")

    def stop_video(self) -> None:
        if self._video:
            self._video.release()
            self._video = None
        if self._video_id:
            with contextlib.suppress(DroneError):
                self._call("live_stop_push", {"video_id": self._video_id}, timeout_s=5)
            self._video_id = None


def _ms() -> int:
    return int(time.time() * 1000)


def distance_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance (haversine), metres."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = (
        math.sin((p2 - p1) / 2) ** 2
        + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    )
    return 2 * 6371000 * math.asin(math.sqrt(a))


def towards(lat: float, lon: float, to_lat: float, to_lon: float, metres: float) -> tuple[float, float]:
    """The point `metres` from (lat, lon) in the direction of (to_lat, to_lon). Over a few
    kilometres a straight line in degrees is accurate to well under a metre."""
    d = distance_m(lat, lon, to_lat, to_lon)
    if d <= metres:
        return to_lat, to_lon
    f = metres / d
    return lat + (to_lat - lat) * f, lon + (to_lon - lon) * f
