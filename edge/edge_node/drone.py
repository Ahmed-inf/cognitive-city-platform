"""Drone bridge: verification flights for the operations centre, with the KB-03 limits in code.

    centre --DroneCommand(verify)--> bridge: connect, check battery, take off, reach the
                                     observation point (indoors: rise to ~1.2 m; outdoors: fly
                                     to the scene), hover and stream through the edge pipeline
                                     (detector on the NPU, tracker, drone_verification rule),
                                     land (indoors) or return to the dock (outdoors)
    bridge --DroneStatus--> centre   every state change and every 2 s in flight (retained)
    pipeline --CityEvent--> centre   the verdict, like any camera event

Safety, in order of precedence (KB-03 11.4, 11.2, 11.5):
  1. "Land now" from the console preempts everything, including a mission still starting.
  2. Automatic landing after `max_flight_s` (60 s for the indoor unit).
  3. Landing at 30 % battery; no take-off below 35 %, or when the level cannot be read.
  4. Video link lost: hold position after 5 s, land after 15 s.
  5. Commands older than 30 s are refused: a queued "verify" must never launch the drone
     long after the operator pressed the button.
  6. Any error while airborne ends in a landing attempt. Indoors the unit only rises and holds;
     it never moves sideways. The Tello also lands by itself if it hears nothing for 15 s.
"Land" is the driver's way to end a flight: the Tello lands where it is; a docked drone returns
to its dock (KB-03 11.2, 11.5: outdoor units return home).

Drivers:
  `TelloDriver`    the lab unit, flown indoors. Speaks the Tello's text protocol over UDP
                   (commands found in SDK 1.3 and 2.0; the lab unit's firmware answers only 1.3).
                   No third-party SDK: djitellopy pulls in PyAV, whose DLLs this PC's
                   application-control policy blocks; OpenCV's bundled FFmpeg decodes the video.
  `DjiDockDriver`  (dji_dock.py) a city drone: an approved enterprise drone in a DJI Dock,
                   registered with GACA, through DJI Cloud API. Written to DJI's published
                   protocol; not flown yet (no DJI hardware here).
  `ReplayDriver`   plays a recorded drone clip through the same path, labelled "replay" everywhere.
"""

import contextlib
import logging
import socket
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

from contracts import CityEvent, DroneCommand, DroneStatus
from edge_node.config import CameraConfig
from edge_node.sources import LiveStream, UdpH264Source, VideoSource

log = logging.getLogger("edge.drone")


class DroneError(RuntimeError):
    pass


@dataclass(frozen=True)
class Target:
    """Where the operator sent the drone (the incident location)."""

    lat: float | None
    lon: float | None
    location_id: str | None = None
    name: str | None = None


class Driver(Protocol):
    mode: str  # "live" | "replay"
    aircraft: str  # shown on the console, e.g. "Tello EDU"
    # True: no take-off until the video works (the Tello). False: the camera streams only once
    # airborne (a docked drone), so the bridge starts the video on arrival at the scene.
    video_before_takeoff: bool

    def connect(self) -> None: ...
    def battery(self) -> int | None: ...
    def height_cm(self) -> int | None: ...
    def start_video(self, location_id: str | None = None) -> VideoSource | LiveStream: ...
    def video_age_s(self) -> float: ...
    def takeoff(self, target: Target) -> None: ...  # returns once airborne (or the flight is accepted)
    def rise(self, cm: int) -> None: ...
    def arrived(self) -> bool: ...  # at the observation point; raises if the flight there failed
    def hold(self) -> None: ...
    def land(self) -> None: ...  # ends the flight: land here, or return to the dock
    def stop_video(self) -> None: ...


# --- Tello text protocol over UDP --------------------------------------------------------------


class TelloDriver:
    """Commands to <drone>:8889 (answers "ok" / "error ..." / a value); state packets arrive on
    local port 8890 ("bat:87;h:0;tof:10;..."); H.264 video on local port 11111.

    The Tello answers only the port that first sent it "command" after power-on, until it is
    switched off (seen on the lab unit; djitellopy also pins 8889). So commands always leave from
    local port 8889, this driver wakes the drone itself, and nothing else may talk to it: a
    "command" from any other port leaves the edge with a dead link until the drone is restarted."""

    mode = "live"
    aircraft = "Tello EDU"
    video_before_takeoff = True  # no take-off without a picture

    def __init__(self, host: str = "192.168.10.1", cmd_timeout_s: float = 7.0):
        self.host, self.cmd_timeout_s = host, cmd_timeout_s
        self._lock = threading.Lock()
        self._sock: socket.socket | None = None
        self._state: dict[str, str] = {}
        self._state_at = 0.0
        self._state_sock: socket.socket | None = None
        self._video: UdpH264Source | None = None

    def _open(self) -> None:
        if self._sock:
            return
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._sock.bind(("", 8889))
        self._state_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._state_sock.bind(("", 8890))
        self._state_sock.settimeout(1.0)
        threading.Thread(target=self._read_state, name="tello-state", daemon=True).start()

    def _read_state(self) -> None:
        while self._state_sock:
            try:
                data, _ = self._state_sock.recvfrom(1024)
            except (TimeoutError, OSError):
                continue
            fields = dict(
                kv.split(":", 1) for kv in data.decode(errors="ignore").strip().split(";") if ":" in kv
            )
            self._state, self._state_at = fields, time.monotonic()

    def send(self, cmd: str, timeout_s: float | None = None, expect: str | None = "ok") -> str:
        """One command, one answer. Answers to earlier, timed-out commands are discarded first."""
        self._open()
        assert self._sock
        with self._lock:
            self._sock.settimeout(0.0)
            with contextlib.suppress(BlockingIOError, OSError):
                while self._sock.recv(1024):
                    pass
            self._sock.settimeout(timeout_s or self.cmd_timeout_s)
            self._sock.sendto(cmd.encode(), (self.host, 8889))
            try:
                answer = self._sock.recv(1024).decode(errors="ignore").strip()
            except TimeoutError as e:
                raise DroneError(f"no answer to '{cmd.split()[0]}' from the drone at {self.host}") from e
        if expect and answer.lower() != expect:
            raise DroneError(f"drone refused '{cmd.split()[0]}': {answer}")
        return answer

    def connect(self) -> None:
        last: Exception | None = None
        for _ in range(3):
            try:
                self.send("command", timeout_s=3)
                break
            except DroneError as e:
                last = e
        else:
            raise DroneError(f"cannot reach the Tello at {self.host}: {last}")
        # state packets (battery, height) start after "command"; on a weak link a late, repeated
        # "ok" can otherwise be read as the answer to "battery?"
        deadline = time.monotonic() + 3
        while self.link_age_s() > 1 and time.monotonic() < deadline:
            time.sleep(0.05)

    def battery(self) -> int | None:
        # no state packets: the drone is off, just switched on, or not in SDK mode. Wake it from
        # this socket (the heartbeat calls this every 10 s), so the edge is the first to talk to it.
        if self.link_age_s() > 3 and not self._wake():
            return None
        if time.monotonic() - self._state_at < 3 and self._state.get("bat", "").isdigit():
            return int(self._state["bat"])
        try:
            answer = self.send("battery?", timeout_s=3, expect=None)
        except DroneError:
            return None
        return int(answer) if answer.isdigit() else None  # anything else: unknown, never a guess

    def _wake(self) -> bool:
        try:
            self.send("command", timeout_s=2)
        except DroneError:
            return False
        deadline = time.monotonic() + 1  # state packets follow "command"
        while self.link_age_s() > 1 and time.monotonic() < deadline:
            time.sleep(0.05)
        return True

    def height_cm(self) -> int | None:
        if time.monotonic() - self._state_at < 3 and "tof" in self._state:
            return int(self._state["tof"])  # time-of-flight sensor: distance to the floor, cm
        return None

    def link_age_s(self) -> float:
        return time.monotonic() - self._state_at if self._state_at else float("inf")

    def start_video(self, location_id: str | None = None) -> UdpH264Source:  # a real drone sees where it is
        self.send("streamon")
        self._video = UdpH264Source(11111)
        return self._video

    def video_age_s(self) -> float:
        return self._video.age_s if self._video else float("inf")

    def takeoff(self, target: Target | None = None) -> None:  # indoors: straight up, where it is
        self.send("takeoff", timeout_s=20)
        # hover 2 s before any move: an "up" sent at once was refused with "No valid imu"
        for _ in range(4):
            self.hold()
            time.sleep(0.5)

    def rise(self, cm: int) -> None:
        self.send(f"up {max(20, min(cm, 100))}", timeout_s=10)

    def arrived(self) -> bool:  # the observation point is right above the take-off spot
        return True

    def hold(self) -> None:
        """Hover in place. An rc command needs no answer and resets the Tello's 15 s failsafe."""
        if self._sock:
            self._sock.sendto(b"rc 0 0 0 0", (self.host, 8889))

    def land(self) -> None:
        self.send("land", timeout_s=15)

    def stop_video(self) -> None:
        if self._video:
            self._video.release()
            self._video = None
        with contextlib.suppress(DroneError):
            self.send("streamoff", timeout_s=3)


# --- replay: a recorded clip through the same path ---------------------------------------------


class ReplayDriver:
    """Stands in when no drone is connected. Plays a recorded drone clip in real time through
    the same pipeline. The battery behaves like a docked drone's: it drains 1 % every 6 s in the
    air (so the limits can be exercised) and charges back 1 % every 3 s on the ground."""

    mode = "replay"
    aircraft = "recorded clip"
    video_before_takeoff = True
    DRAIN_S, CHARGE_S = 6.0, 3.0

    def __init__(
        self, clip: Path, speed: float = 1.0, clock=time.monotonic, by_location: dict[str, Path] | None = None
    ):
        # by_location: the recorded view that stands in for each location (data/geo/riyadh.json,
        # drone.replay_clips), so a flight to a quiet junction does not replay a crash scene
        self.clip, self.speed, self._clock = clip, speed, clock
        self.by_location = dict(by_location or {})
        self._height = 0
        self._video: VideoSource | None = None
        self._level, self._since, self._airborne = 100.0, clock(), False

    def _settle(self) -> None:
        now = self._clock()
        dt, self._since = now - self._since, now
        rate = -1 / self.DRAIN_S if self._airborne else 1 / self.CHARGE_S
        self._level = min(100.0, max(0.0, self._level + rate * dt * self.speed))

    def connect(self) -> None:
        for clip in {self.clip, *self.by_location.values()}:
            if not clip.exists():
                raise DroneError(f"replay clip not found: {clip}")

    def battery(self) -> int | None:
        self._settle()
        return int(self._level)

    def height_cm(self) -> int | None:
        return self._height

    def start_video(self, location_id: str | None = None) -> VideoSource:
        clip = self.by_location.get(location_id or "", self.clip)
        log.info("replay: %s stands in for the view at %s", clip.name, location_id or "the incident")
        self._video = VideoSource(str(clip), loop=True)
        return self._video

    def video_age_s(self) -> float:
        return 0.0

    def takeoff(self, target: Target | None = None) -> None:
        self._settle()
        self._airborne = True
        time.sleep(2 / self.speed)
        self._height = 80

    def rise(self, cm: int) -> None:
        time.sleep(1 / self.speed)
        self._height += cm

    def arrived(self) -> bool:
        return True

    def hold(self) -> None:
        pass

    def land(self) -> None:
        time.sleep(2 / self.speed)
        self._height = 0
        self._settle()
        self._airborne = False

    def stop_video(self) -> None:
        if self._video:
            self._video.release()
            self._video = None


# --- the bridge ----------------------------------------------------------------------------------


@dataclass
class Limits:
    max_flight_s: float = 60.0  # KB-03 11.4
    takeoff_min_battery: int = 35
    land_battery: int = 30  # KB-03 11.2
    video_hold_s: float = 5.0  # KB-03 11.5
    video_land_s: float = 15.0
    rise_cm: int = 40  # take-off leaves the Tello at ~0.8 m; +40 cm = ~1.2 m (KB-03 9.3: max 2 m)
    command_max_age_s: float = 30.0
    observe_s: float = 10.0  # KB-03 12.1: hover and stream this long before a verdict
    status_every_s: float = 2.0
    idle_every_s: float = 10.0


# runs the pipeline for one flight: (camera, source, where, extra payload, stop, on_frame, on_event)
PipelineRunner = Callable[..., dict]


class DroneBridge:
    def __init__(
        self,
        drone_id: str,
        driver: Driver,
        cam: CameraConfig,
        run_pipeline: PipelineRunner,
        publish_status: Callable[[DroneStatus], None],
        feed_url: str | None = None,
        limits: Limits | None = None,
    ):
        self.drone_id, self.driver, self.run_pipeline = drone_id, driver, run_pipeline
        self.publish_status, self.feed_url = publish_status, feed_url
        self.limits = limits or Limits()
        # one verdict per flight, after the observation time (KB-03 12.1, 5.3)
        self.cam = replace(
            cam,
            rules=replace(cam.rules, drone_first_report_s=self.limits.observe_s, drone_report_every_s=1e9),
        )
        self.land_now = threading.Event()
        self._busy = threading.Lock()
        self._mission: str | None = None
        self._closed = threading.Event()
        self._heartbeat = threading.Thread(target=self._idle_loop, name="drone-heartbeat", daemon=True)

    def start(self) -> None:
        self._status("idle", message="ready")
        self._heartbeat.start()

    def close(self, wait_s: float = 25.0) -> None:
        """Stop; if a flight is on, land it and wait for it to finish."""
        self._closed.set()
        self.land_now.set()
        if self._busy.acquire(timeout=wait_s):
            self._busy.release()

    # --- status
    def _status(self, state: str, mission_id: str | None = None, **kw) -> None:
        try:
            bat = self.driver.battery()
        except Exception:  # noqa: BLE001 - status must never break a flight
            bat = None
        st = DroneStatus(
            drone_id=self.drone_id,
            state=state,
            mission_id=mission_id,
            mode=self.driver.mode,
            aircraft=self.driver.aircraft,
            battery=bat,
            height_cm=self.driver.height_cm(),
            **kw,
        )
        try:
            self.publish_status(st)
        except Exception:
            log.exception("could not publish drone status")

    def _idle_loop(self) -> None:
        while not self._closed.wait(self.limits.idle_every_s):
            if self._mission is None:
                self._status("idle", message="ready")

    # --- commands (called from the MQTT thread: never block here)
    def handle(self, cmd: DroneCommand) -> None:
        if cmd.cmd == "land":
            log.warning("LAND NOW from %s", cmd.requested_by)
            self.land_now.set()
            return
        age = (datetime.now(UTC) - cmd.sent_at).total_seconds()
        if age > self.limits.command_max_age_s:
            log.warning("refusing %s: command is %.0f s old", cmd.mission_id, age)
            self._status("failed", cmd.mission_id, message=f"refused: the request is {age:.0f} s old")
            return
        if not self._busy.acquire(blocking=False):
            self._status("failed", cmd.mission_id, message=f"refused: already flying {self._mission}")
            return
        self._mission = cmd.mission_id
        self.land_now.clear()
        threading.Thread(target=self._fly, args=(cmd,), name=f"mission-{cmd.mission_id}", daemon=True).start()

    # --- one verification flight
    def _fly(self, cmd: DroneCommand) -> None:
        lim, d, mid = self.limits, self.driver, cmd.mission_id
        airborne, verdict, outcome, reason = False, {"id": None}, "landed", "flight complete"
        stop_pipeline = threading.Event()
        pipe_thread: threading.Thread | None = None
        t_air: float | None = None

        def on_event(ev: CityEvent) -> None:
            if ev.event_type == "drone_verification" and verdict["id"] is None:
                verdict["id"] = ev.event_id
                self._status(
                    "on_scene",
                    mid,
                    verdict_event_id=ev.event_id,
                    feed_url=self.feed_url,
                    message=ev.description,
                    flight_s=_since(t_air),
                )

        try:
            self._status("connecting", mid, message=f"to {cmd.location_name or cmd.incident_id}")
            d.connect()
            bat = d.battery()
            if bat is None or bat < lim.takeoff_min_battery:  # unknown counts as too low
                outcome, reason = (
                    "aborted",
                    "battery level unknown: no take-off"
                    if bat is None
                    else f"battery {bat} %: below the {lim.takeoff_min_battery} % take-off minimum",
                )
                return
            video = d.start_video(cmd.location_id) if d.video_before_takeoff else None
            if self.land_now.is_set():
                outcome, reason = "aborted", "land requested before take-off"
                return
            self._status("taking_off", mid, feed_url=self.feed_url if video else None)
            d.takeoff(Target(cmd.lat, cmd.lon, cmd.location_id, cmd.location_name))
            airborne, t_air = True, time.monotonic()
            if not self.land_now.is_set():
                d.rise(lim.rise_cm)
            where = {
                "lat": cmd.lat,
                "lon": cmd.lon,
                "location_id": cmd.location_id,
                "location_name": cmd.location_name,
            }
            extra = {
                "mission_id": mid,
                "incident_id": cmd.incident_id,
                "mode": d.mode,
                "aircraft": d.aircraft,
                "indoor_unit": isinstance(d, TelloDriver),
            }
            last_status = last_hold = 0.0
            held = False
            while True:
                now = time.monotonic()
                flight_s = now - t_air
                if self.land_now.is_set():
                    outcome, reason = "aborted", "operator pressed land"
                    break
                if flight_s >= lim.max_flight_s:
                    reason = f"{lim.max_flight_s:.0f} s flight limit reached" + (
                        " (KB-03 11.4)" if isinstance(d, TelloDriver) else ""
                    )
                    break
                bat = d.battery()
                if bat is not None and bat <= lim.land_battery:
                    outcome, reason = "aborted", f"battery {bat} % (KB-03 11.2)"
                    break
                if pipe_thread is None:  # on the way to the observation point
                    if d.arrived():
                        if video is None:
                            video = d.start_video(cmd.location_id)
                        pipe_thread = threading.Thread(
                            target=self.run_pipeline,
                            kwargs={
                                "cam": self.cam,
                                "source": video,
                                "where": where,
                                "extra": extra,
                                "stop": stop_pipeline,
                                "on_event": on_event,
                                "run_name": mid,
                            },
                            name=f"pipeline-{mid}",
                            daemon=True,
                        )
                        pipe_thread.start()
                        self._status(
                            "on_scene",
                            mid,
                            feed_url=self.feed_url,
                            flight_s=round(flight_s, 1),
                            message="observing",
                        )
                        last_status = now
                    elif now - last_status >= lim.status_every_s:
                        self._status(
                            "en_route", mid, flight_s=round(flight_s, 1), message="flying to the scene"
                        )
                        last_status = now
                    time.sleep(0.2)
                    continue
                age = d.video_age_s()
                if age >= lim.video_land_s:
                    outcome, reason = "aborted", f"video link lost for {age:.0f} s (KB-03 11.5)"
                    break
                if not pipe_thread.is_alive():
                    outcome, reason = "aborted", "verification pipeline stopped"
                    break
                if now - last_hold >= 1.0:
                    d.hold()
                    last_hold = now
                if now - last_status >= lim.status_every_s:
                    held = age >= lim.video_hold_s
                    self._status(
                        "on_scene",
                        mid,
                        feed_url=self.feed_url,
                        flight_s=round(flight_s, 1),
                        verdict_event_id=verdict["id"],
                        message="video link lost: holding position"
                        if held
                        else ("verdict sent" if verdict["id"] else "observing"),
                    )
                    last_status = now
                time.sleep(0.2)
        except Exception as e:  # every failure must still end on the ground
            outcome, reason = ("aborted" if airborne else "failed"), f"{type(e).__name__}: {e}"
            log.exception("mission %s", mid)
        finally:
            stop_pipeline.set()
            if airborne:
                self._status("landing", mid, message=reason, flight_s=_since(t_air))
                for attempt in range(3):
                    try:
                        d.land()
                        break
                    except Exception:
                        log.exception("land attempt %d failed", attempt + 1)
                        d.hold()
            if pipe_thread:
                pipe_thread.join(15)
            with contextlib.suppress(Exception):
                d.stop_video()
            if outcome == "landed" and verdict["id"] is None:
                reason += "; inconclusive: nothing was tracked for 2 s (KB-03 13.4)"
            self._status(outcome, mid, message=reason, verdict_event_id=verdict["id"], flight_s=_since(t_air))
            log.info("mission %s: %s (%s)", mid, outcome, reason)
            self._mission = None
            self.land_now.clear()
            self._busy.release()
            self._status("idle", message="ready")


def _since(t: float | None) -> float | None:
    return round(time.monotonic() - t, 1) if t else None
