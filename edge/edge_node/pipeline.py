"""The edge loop: frame -> detect (NPU) -> track -> rules -> CityEvent (+ keyframes) -> MQTT.

Same loop for a fixed camera, a webcam, an uploaded video and the drone feed. For a
file, `realtime=True` paces it like a live camera; `False` processes as fast as the
hardware allows (uploads).

Hooks for the edge service (all optional): `stop` ends a live run, `on_frame` receives each
annotated frame (live feed), `on_progress` the fraction of a file done, `on_event` each event
once its keyframes are saved. `location` and `extra_payload` let the drone report at the
incident it was sent to, and uploads say which job they came from.
"""

import json
import logging
import statistics
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

import cv2
import imageio_ffmpeg
import numpy as np

from contracts import CityEvent, GeoPoint, MediaRef
from edge_node.annotate import draw
from edge_node.config import CameraConfig
from edge_node.detector import COCO_PERSON, COCO_VEHICLES, Detector
from edge_node.publisher import Publisher
from edge_node.rules import Hit, RuleEngine
from edge_node.sources import UdpH264Source, VideoSource
from edge_node.tracking import Tracker

log = logging.getLogger("edge.pipeline")

KEYFRAME_OFFSETS = (-2.0, -1.0, 0.0, 1.0, 3.0)  # seconds around the trigger


@dataclass
class Pending:
    event: CityEvent
    trigger_t: float
    frames: dict[float, np.ndarray] = field(default_factory=dict)


@dataclass
class Where:
    """Where events are reported, when that is not the camera's fixed position (the drone)."""

    lat: float
    lon: float
    location_id: str | None = None
    location_name: str | None = None


class EdgePipeline:
    def __init__(
        self,
        cam: CameraConfig,
        source: str | VideoSource | UdpH264Source,
        model_xml: Path,
        device: str,
        mqtt_url: str | None,
        media_root: Path,
        realtime: bool,
        show: bool = False,
        max_seconds: float | None = None,
        conf: float = 0.3,
        state_dir: Path = Path("data/edge_state"),
        where: Where | None = None,
        extra_payload: dict | None = None,
        stop: threading.Event | None = None,
        on_frame: Callable[[np.ndarray], None] | None = None,
        on_progress: Callable[[float], None] | None = None,
        on_event: Callable[[CityEvent], None] | None = None,
        run_name: str | None = None,
    ):
        self.cam, self.source, self.realtime, self.show, self.max_seconds = (
            cam,
            source,
            realtime,
            show,
            max_seconds,
        )
        self.cap = VideoSource(source) if isinstance(source, str) else source
        self.source = self.cap.source  # a printable name (summary.json, logs)
        self.is_file = self.cap.is_file
        self.fps, self.w, self.h = self.cap.fps, self.cap.width, self.cap.height
        self.where, self.extra_payload = where, extra_payload or {}
        self.stop, self.on_frame, self.on_progress, self.on_event = stop, on_frame, on_progress, on_event
        self.detector = Detector(model_xml, device, conf=conf, classes={COCO_PERSON, *COCO_VEHICLES})
        self.tracker = Tracker(self.fps)
        self.rules = RuleEngine(cam, self.w, self.h)
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ") + (f"_{run_name}" if run_name else "")
        self.media_root = media_root
        self.run_rel = Path("edge") / cam.camera_id / stamp
        self.run_dir = media_root / self.run_rel
        self.run_dir.mkdir(parents=True, exist_ok=True)
        # the outbox lives outside media_root: media is served over HTTP, the outbox is not
        self.publisher = Publisher(
            mqtt_url,
            self.run_dir / "events.jsonl",
            source_id=cam.camera_id,
            outbox_dir=state_dir / cam.camera_id,
        )
        self.ring: deque[tuple[float, np.ndarray]] = deque(maxlen=int(self.fps * 2.5))
        self.pending: list[Pending] = []
        self.flagged: set[int] = set()
        self.banners: list[str] = []
        self.events: list[dict] = []

    # ---- events ---------------------------------------------------------------------------
    def _make_event(self, hit: Hit, t: float) -> CityEvent:
        w = self.where or Where(self.cam.lat, self.cam.lon, self.cam.location_id, self.cam.location_name)
        return CityEvent(
            source_type="drone" if self.cam.source_type == "drone" else "camera",
            source_id=self.cam.camera_id,
            event_type=hit.event_type,
            location=GeoPoint(lat=w.lat, lon=w.lon),
            location_id=w.location_id,
            location_name=w.location_name,
            confidence=hit.confidence,
            description=hit.description,
            payload={
                **hit.payload,
                "track_ids": hit.track_ids,
                "device": self.detector.device,
                **self.extra_payload,
            },
            media=MediaRef(
                clip_uri=str((self.run_rel / "annotated.mp4").as_posix()),
                video_offset_s=round(t, 2) if self.is_file else None,
            ),
        )

    def _frame_near(self, target: float) -> np.ndarray | None:
        if not self.ring:
            return None
        return min(self.ring, key=lambda p: abs(p[0] - target))[1]

    def _finish(self, p: Pending) -> None:
        names = []
        for off in KEYFRAME_OFFSETS:
            frame = p.frames.get(off)
            if frame is None:
                continue
            name = f"{p.event.event_id}_{'m' if off < 0 else 'p'}{abs(off):.0f}s.jpg"
            cv2.imwrite(str(self.run_dir / name), frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
            names.append(str((self.run_rel / name).as_posix()))
        p.event.media.keyframes = names
        self.publisher.publish(p.event)
        self.events.append(json.loads(p.event.model_dump_json()))
        if self.on_event:
            self.on_event(p.event)
        log.info(
            "EVENT %s %s conf=%.2f t=%.1fs  %s",
            p.event.event_type,
            p.event.source_id,
            p.event.confidence,
            p.trigger_t,
            p.event.description,
        )

    def _handle_hits(self, hits: list[Hit], t: float) -> None:
        for hit in hits:
            ev = self._make_event(hit, t)
            p = Pending(ev, t)
            for off in KEYFRAME_OFFSETS:
                if off <= 0:
                    f = self._frame_near(t + off)
                    if f is not None:
                        p.frames[off] = f
            self.pending.append(p)
            self.flagged.update(hit.track_ids)
            self.banners.append(f"{hit.event_type.value.upper()}  t={t:.1f}s  {hit.description}")

    def _collect_pending(self, t: float, frame: np.ndarray, final: bool = False) -> None:
        still = []
        for p in self.pending:
            for off in KEYFRAME_OFFSETS:
                if off > 0 and off not in p.frames and t >= p.trigger_t + off:
                    p.frames[off] = frame
            if final or t >= p.trigger_t + max(KEYFRAME_OFFSETS):
                self._finish(p)
            else:
                still.append(p)
        self.pending = still

    # ---- main loop ------------------------------------------------------------------------
    def run(self) -> dict:
        out_path = self.run_dir / "annotated.mp4"
        writer = imageio_ffmpeg.write_frames(
            str(out_path),
            (self.w, self.h),
            fps=self.fps,
            codec="libx264",
            pix_fmt_in="bgr24",
            output_params=["-preset", "veryfast", "-crf", "26", "-movflags", "+faststart"],
            macro_block_size=1,
        )
        writer.send(None)
        infer_ms: list[float] = []
        loop_fps, n, t, frame = 0.0, 0, 0.0, None
        last_progress = 0.0
        wall0 = time.perf_counter()
        log.info(
            "source=%s %dx%d@%.1f  device=%s (%s)",
            self.source,
            self.w,
            self.h,
            self.fps,
            self.detector.device,
            self.detector.device_name,
        )
        try:
            while True:
                tick = time.perf_counter()
                if self.stop is not None and self.stop.is_set():
                    break
                ok, frame = self.cap.read()
                if not ok or frame is None:
                    break
                t = n / self.fps if self.is_file else tick - wall0
                if self.max_seconds and t > self.max_seconds:
                    break
                t_inf = time.perf_counter()
                dets = self.detector(frame)
                infer_ms.append((time.perf_counter() - t_inf) * 1000)
                tracks = self.tracker.update(dets, t)
                self.ring.append((t, frame))
                self._handle_hits(self.rules.step(t, tracks), t)
                flow = self.rules.flow(t, tracks)
                if flow is not None:
                    self.publisher.publish(self._make_event(flow, t))
                self._collect_pending(t, frame)

                vis = draw(
                    frame,
                    tracks,
                    self.rules.road,
                    self.rules.crosswalk,
                    self.flagged,
                    self.banners,
                    loop_fps,
                    statistics.fmean(infer_ms[-30:]),
                    self.detector.device,
                    t,
                )
                writer.send(np.ascontiguousarray(vis).tobytes())
                if self.on_frame:
                    self.on_frame(vis)
                if self.on_progress and self.cap.frame_count and tick - last_progress > 1.0:
                    self.on_progress(min(1.0, (n + 1) / self.cap.frame_count))
                    last_progress = tick
                if self.show:
                    cv2.imshow(self.cam.camera_id, vis)
                    if cv2.waitKey(1) & 0xFF == 27:
                        break
                dt = time.perf_counter() - tick
                loop_fps = 0.9 * loop_fps + 0.1 * (1.0 / max(dt, 1e-6)) if n else 1.0 / max(dt, 1e-6)
                n += 1
                if self.realtime and self.is_file:
                    lag = n / self.fps - (time.perf_counter() - wall0)
                    if lag > 0:
                        time.sleep(lag)
        finally:
            if frame is not None:
                self._collect_pending(t, frame, final=True)
            writer.close()
            self.cap.release()
            self.publisher.close()
            if self.show:
                cv2.destroyAllWindows()

        wall = time.perf_counter() - wall0
        q = sorted(infer_ms) or [0.0]
        summary = {
            "camera_id": self.cam.camera_id,
            "source": self.source,
            "device": self.detector.device,
            "device_name": self.detector.device_name,
            "frames": n,
            "video_seconds": round(n / self.fps, 2),
            "wall_seconds": round(wall, 2),
            "pipeline_fps": round(n / wall, 1) if wall else 0.0,
            "infer_ms_p50": round(q[len(q) // 2], 2),
            "infer_ms_p95": round(q[int(len(q) * 0.95) - 1 if len(q) > 1 else 0], 2),
            "events": [
                {k: e[k] for k in ("event_type", "confidence", "description")}
                | {"t": e["media"]["video_offset_s"]}
                for e in self.events
            ],
            "annotated_video": str(out_path),
        }
        (self.run_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        return summary
