"""ByteTrack (Roboflow `trackers` package) plus a short motion history per track.

Speeds are measured in box-heights per second, not pixels, so the same thresholds
work for a car close to the camera and a car 200 m away.
"""

from collections import deque
from dataclasses import dataclass, field

import numpy as np
import supervision as sv
from trackers import ByteTrackTracker

from edge_node.detector import Detections


@dataclass
class Track:
    tid: int
    class_id: int
    box: np.ndarray  # x1, y1, x2, y2
    conf: float
    first_t: float
    last_t: float
    hist: deque = field(default_factory=lambda: deque(maxlen=400))  # (t, cx, cy, h)
    on_road: bool = True
    in_crosswalk: bool = False
    still_since: float | None = None
    last_moving_t: float | None = None
    peak_speed: float = 0.0
    lying_since: float | None = None

    @property
    def height(self) -> float:
        return float(max(self.box[3] - self.box[1], 1.0))

    @property
    def width(self) -> float:
        return float(max(self.box[2] - self.box[0], 1.0))

    @property
    def ground_point(self) -> tuple[float, float]:
        """Bottom centre of the box: where the object touches the road."""
        return float((self.box[0] + self.box[2]) / 2), float(self.box[3])

    def speed(self, span_s: float = 0.5) -> float:
        """Box-heights per second over roughly the last `span_s` seconds."""
        if len(self.hist) < 2:
            return 0.0
        t1, x1, y1, h1 = self.hist[-1]
        for t0, x0, y0, h0 in reversed(self.hist):
            if t1 - t0 >= span_s:
                break
        if t1 - t0 <= 0:
            return 0.0
        return float(np.hypot(x1 - x0, y1 - y0) / max((h0 + h1) / 2, 1.0) / (t1 - t0))

    def max_displacement(self, window_s: float) -> float | None:
        """Largest distance from the current position over the window, in box-heights.
        None until the track has been observed for (almost) the whole window."""
        t1, x1, y1, _ = self.hist[-1]
        pts = [(t, x, y, h) for t, x, y, h in self.hist if t1 - t <= window_s]
        if t1 - pts[0][0] < 0.9 * window_s:
            return None
        hs = np.median([p[3] for p in pts])
        return float(max(np.hypot(x - x1, y - y1) for _, x, y, _ in pts) / max(hs, 1.0))


class Tracker:
    def __init__(self, fps: float):
        # Roboflow `trackers` (Apache-2.0) ByteTrack: two-stage association, high then low confidence.
        self.bt = ByteTrackTracker(
            lost_track_buffer=int(fps * 2),
            frame_rate=fps,
            track_activation_threshold=0.45,
            high_conf_det_threshold=0.5,
            minimum_consecutive_frames=2,
        )
        self.tracks: dict[int, Track] = {}

    def update(self, det: Detections, t: float) -> list[Track]:
        sv_det = sv.Detections(xyxy=det.xyxy, confidence=det.confidence, class_id=det.class_id)
        out = self.bt.update(sv_det, timestamp=t)
        active = []
        for box, conf, cls, tid in zip(out.xyxy, out.confidence, out.class_id, out.tracker_id):
            tid = int(tid)
            if tid < 0:  # detection not (yet) confirmed as a track
                continue
            tr = self.tracks.get(tid)
            if tr is None:
                tr = self.tracks[tid] = Track(tid, int(cls), box, float(conf), t, t)
            tr.box, tr.conf, tr.last_t = box, float(conf), t
            cx, cy = float((box[0] + box[2]) / 2), float((box[1] + box[3]) / 2)
            tr.hist.append((t, cx, cy, tr.height))
            active.append(tr)
        # forget tracks unseen for 10 s
        for tid in [k for k, v in self.tracks.items() if t - v.last_t > 10]:
            del self.tracks[tid]
        return active
