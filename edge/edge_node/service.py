"""The edge service: one long-running process on the edge box that takes work from the centre.

    edge-node serve --drone tello --tello-ip 192.168.10.1     (the Tello EDU lab unit)
    edge-node serve --drone dji --dji-dock-sn ... --dji-aircraft-sn ... --dji-rtmp ...
                                                              (a docked DJI drone; not flown yet)
    edge-node serve --drone replay                            (no drone: recorded clip, labelled)

It listens on MQTT for
  - video jobs (city/edge/<site>/jobs): an uploaded clip runs through the edge pipeline with
    the chosen camera profile, as fast as the NPU allows; progress goes back to the centre;
  - drone commands (city/drone/<id>/commands): verification flights through DroneBridge;
and serves the live annotated video of whatever is running as MJPEG (feeds.py).

The MQTT session is persistent (clean_start=False, kept for a day), so jobs sent while the box
is offline are delivered when it comes back. Drone commands are not safe to replay late; the
bridge refuses any older than 30 s. The broker publishes "offline" for the drone if this
process dies (last will), so the console disables the drone button.
"""

import json
import logging
import queue
import shutil
import signal
import threading
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

import paho.mqtt.client as mqtt
from paho.mqtt.packettypes import PacketTypes
from paho.mqtt.properties import Properties
from pydantic import ValidationError

from contracts import (
    DroneCommand,
    DroneStatus,
    EdgeJob,
    JobStatus,
    drone_command_topic,
    drone_status_topic,
    edge_jobs_topic,
    job_status_topic,
)
from edge_node.config import CameraConfig
from edge_node.drone import Driver, DroneBridge, Limits
from edge_node.feeds import FrameHub, serve
from edge_node.pipeline import EdgePipeline, Where

log = logging.getLogger("edge.service")


@dataclass
class ServiceConfig:
    site: str
    mqtt_url: str
    cameras_dir: Path
    media_root: Path
    state_dir: Path
    default_model: Path
    device: str
    feed_host: str = "127.0.0.1"
    feed_port: int = 8091
    feed_public: str = "localhost"  # host name browsers use to reach the feeds
    drone_id: str = "drone-tello-01"
    drone_model: Path | None = None  # None = the camera profile's model
    drone_limits: Limits | None = None  # None = the indoor unit's (Limits())


class EdgeService:
    def __init__(self, cfg: ServiceConfig, driver: Driver | None):
        self.cfg = cfg
        self.hub = FrameHub()
        self.jobs: queue.Queue[EdgeJob] = queue.Queue()
        self.stop = threading.Event()
        u = urlparse(cfg.mqtt_url)
        self.client = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2, client_id=f"edge-{cfg.site}", protocol=mqtt.MQTTv5
        )
        if u.username:
            self.client.username_pw_set(u.username, u.password)
        if u.scheme == "mqtts":
            self.client.tls_set()
        self.client.on_connect, self.client.on_message = self._on_connect, self._on_message
        self.client.reconnect_delay_set(min_delay=1, max_delay=10)
        self._host, self._port = u.hostname or "localhost", u.port or 1883

        self.bridge: DroneBridge | None = None
        if driver is not None:
            cam = CameraConfig.load(cfg.cameras_dir / f"{cfg.drone_id}.yaml")
            will = DroneStatus(
                drone_id=cfg.drone_id, state="offline", mode=driver.mode, message="edge service stopped"
            )
            self.client.will_set(drone_status_topic(cfg.drone_id), will.model_dump_json(), qos=1, retain=True)
            self.bridge = DroneBridge(
                cfg.drone_id,
                driver,
                cam,
                self._run_drone_pipeline,
                self._publish_drone,
                feed_url=self._feed_url(cfg.drone_id),
                limits=cfg.drone_limits or Limits(),
            )

    def _feed_url(self, stream: str) -> str:
        return f"http://{self.cfg.feed_public}:{self.cfg.feed_port}/feeds/{stream}.mjpg"

    # --- MQTT
    def _on_connect(self, client, _userdata, _flags, reason, _props):
        subs = [(edge_jobs_topic(self.cfg.site), 1)]
        if self.bridge:
            subs.append((drone_command_topic(self.cfg.drone_id), 1))
        client.subscribe(subs)
        log.info(
            "connected to %s:%s (%s); listening on %s", self._host, self._port, reason, [s[0] for s in subs]
        )

    def _on_message(self, _client, _userdata, msg):
        try:
            if msg.topic.startswith("city/drone/") and self.bridge:
                self.bridge.handle(DroneCommand.model_validate_json(msg.payload))
            elif msg.topic == edge_jobs_topic(self.cfg.site):
                job = EdgeJob.model_validate_json(msg.payload)
                log.info("job %s queued (%s as %s)", job.job_id, job.path, job.camera_id)
                self._publish_job(JobStatus(job_id=job.job_id, state="queued"))
                self.jobs.put(job)
        except ValidationError as e:
            log.warning("ignored message on %s: %s", msg.topic, e.errors()[:2])

    def _publish_drone(self, st: DroneStatus) -> None:
        self.client.publish(drone_status_topic(st.drone_id), st.model_dump_json(), qos=1, retain=True)

    def _publish_job(self, js: JobStatus) -> None:
        self.client.publish(job_status_topic(js.job_id), js.model_dump_json(), qos=1)

    # --- drone flights: the pipeline the bridge runs while hovering
    def _run_drone_pipeline(self, *, cam, source, where, extra, stop, on_event, run_name) -> dict:
        model = self.cfg.drone_model or (Path(cam.model) if cam.model else self.cfg.default_model)
        pipe = EdgePipeline(
            cam=cam,
            source=source,
            model_xml=model,
            device=self.cfg.device,
            mqtt_url=self.cfg.mqtt_url,
            media_root=self.cfg.media_root,
            realtime=True,
            state_dir=self.cfg.state_dir,
            where=Where(**where),
            extra_payload=extra,
            stop=stop,
            on_frame=lambda f: self.hub.put(self.cfg.drone_id, f),
            on_event=on_event,
            run_name=run_name,
        )
        try:
            return pipe.run()
        finally:
            self.hub.end(self.cfg.drone_id)

    # --- uploaded videos, one at a time (the NPU is shared with the drone and live cameras)
    def _job_loop(self) -> None:
        while not self.stop.is_set():
            try:
                job = self.jobs.get(timeout=1)
            except queue.Empty:
                continue
            try:
                self._run_job(job)
            except BaseException:  # never let one job take the queue down with it
                log.exception("job loop: %s", job.job_id)

    def _resolve(self, job: EdgeJob) -> Path:
        local = self.cfg.media_root / job.path
        if local.is_file():
            return local
        if not job.media_url:
            raise FileNotFoundError(f"{job.path} is not in the shared media folder and has no download URL")
        dest = self.cfg.state_dir / "downloads" / job.job_id / Path(job.path).name
        dest.parent.mkdir(parents=True, exist_ok=True)
        log.info("downloading %s", job.media_url)
        with (
            urllib.request.urlopen(job.media_url, timeout=60) as r,
            dest.open("wb") as f,
        ):  # URL set by the centre
            shutil.copyfileobj(r, f)
        return dest

    def _run_job(self, job: EdgeJob) -> None:
        feed = self._feed_url(job.job_id)
        self._publish_job(JobStatus(job_id=job.job_id, state="running", feed_url=feed))
        try:
            profile = self.cfg.cameras_dir / f"{job.camera_id}.yaml"
            if not profile.is_file():
                raise FileNotFoundError(f"no camera profile {job.camera_id} on this edge box")
            cam = CameraConfig.load(profile)
            path = self._resolve(job)
            pipe = EdgePipeline(
                cam=cam,
                source=str(path),
                model_xml=Path(cam.model) if cam.model else self.cfg.default_model,
                device=self.cfg.device,
                mqtt_url=self.cfg.mqtt_url,
                media_root=self.cfg.media_root,
                realtime=False,
                state_dir=self.cfg.state_dir,
                extra_payload={"upload_job": job.job_id},
                stop=self.stop,
                on_frame=lambda f: self.hub.put(job.job_id, f),
                on_progress=lambda p: self._publish_job(
                    JobStatus(job_id=job.job_id, state="running", progress=round(p, 3), feed_url=feed)
                ),
                run_name=job.job_id,
            )
            summary = pipe.run()
            self._publish_job(
                JobStatus(
                    job_id=job.job_id,
                    state="done",
                    progress=1.0,
                    clip_uri=(pipe.run_rel / "annotated.mp4").as_posix(),
                    summary={
                        k: summary[k]
                        for k in (
                            "frames",
                            "video_seconds",
                            "wall_seconds",
                            "pipeline_fps",
                            "infer_ms_p50",
                            "device",
                        )
                    }
                    | {"events": summary["events"]},
                )
            )
            log.info("job %s done: %d events", job.job_id, len(summary["events"]))
        except Exception as e:  # every failure is reported to the console
            log.exception("job %s failed", job.job_id)
            self._publish_job(JobStatus(job_id=job.job_id, state="failed", error=f"{type(e).__name__}: {e}"))
        finally:
            self.hub.end(job.job_id)

    # --- lifecycle
    def run(self) -> None:
        serve(self.hub, self.cfg.feed_host, self.cfg.feed_port)
        props = Properties(PacketTypes.CONNECT)
        props.SessionExpiryInterval = 24 * 3600  # keep queued jobs for a day while we are away
        self.client.connect_async(self._host, self._port, keepalive=30, clean_start=False, properties=props)
        self.client.loop_start()
        threading.Thread(target=self._job_loop, name="jobs", daemon=True).start()
        if self.bridge:
            time.sleep(1.0)  # let the connection come up so the first "idle" is not lost
            self.bridge.start()
        for sig in (signal.SIGINT, signal.SIGTERM):
            signal.signal(sig, lambda *_: self.stop.set())
        log.info(
            "edge service %s running (drone: %s)",
            self.cfg.site,
            self.bridge.driver.mode if self.bridge else "none",
        )
        while not self.stop.wait(1.0):
            pass
        if self.bridge:
            self.bridge.close()  # lands the drone if a flight is on, and waits for it
            self._publish_drone(
                DroneStatus(drone_id=self.cfg.drone_id, state="offline", message="edge service stopped")
            )
        time.sleep(0.5)
        self.client.loop_stop()
        self.client.disconnect()


def describe(cfg: ServiceConfig) -> str:
    return json.dumps({k: str(v) for k, v in cfg.__dict__.items()}, indent=2)
