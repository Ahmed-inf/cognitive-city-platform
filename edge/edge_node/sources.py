"""Where frames come from: a video file, a webcam, a stream URL, or a drone's live video.

All of them look the same to the pipeline: read() -> (ok, frame), plus fps and size.
"""

import logging
import threading
import time
from pathlib import Path

import cv2
import numpy as np

log = logging.getLogger("edge.sources")


class SourceError(RuntimeError):
    """A video source that cannot be opened. An ordinary exception (not SystemExit), so a worker
    thread reports it as a failed job instead of dying with it."""


class VideoSource:
    """A file, webcam index or stream URL, through OpenCV. `loop=True` restarts a file at its end
    (the drone replay clip)."""

    def __init__(self, source: str, loop: bool = False):
        self.source, self.loop = source, loop
        self.is_file = Path(source).exists()
        if source.isdigit():
            self.cap = cv2.VideoCapture(int(source), cv2.CAP_DSHOW)
        else:
            self.cap = cv2.VideoCapture(source)
        if not self.cap.isOpened():
            raise SourceError(f"cannot open video source: {Path(source).name if self.is_file else source}")
        self.fps = self.cap.get(cv2.CAP_PROP_FPS) or 25.0
        self.width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        self.height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        n = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
        self.frame_count = n if self.is_file and n > 0 and not loop else None

    def read(self) -> tuple[bool, np.ndarray | None]:
        ok, frame = self.cap.read()
        if not ok and self.loop and self.is_file:
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ok, frame = self.cap.read()
        return ok, frame

    def release(self) -> None:
        self.cap.release()


class LiveStream:
    """A drone's live video through OpenCV's bundled FFmpeg: the Tello's raw H.264 over UDP, or
    the RTMP stream a DJI dock pushes to the edge's media server. A reader thread keeps only the
    newest frame, so a slow consumer sees the present, not a growing backlog; `age_s` says how
    long since the last frame (link watchdog)."""

    def __init__(self, url: str, label: str, first_frame_timeout_s: float = 10.0, hint: str = ""):
        self.source = label
        self.cap = cv2.VideoCapture(url, cv2.CAP_FFMPEG)
        self.is_file, self.frame_count, self.fps = False, None, 30.0
        self._frame: np.ndarray | None = None
        self._seq, self._taken = 0, 0
        self._at = 0.0
        self._cv = threading.Condition()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._read, name="tello-video", daemon=True)
        self._thread.start()
        with self._cv:
            if not self._cv.wait_for(lambda: self._frame is not None, first_frame_timeout_s):
                self.release()
                raise TimeoutError(f"no video from {label}" + (f" ({hint})" if hint else ""))
        self.height, self.width = self._frame.shape[:2]

    def _read(self) -> None:
        while not self._stop.is_set():
            ok, frame = self.cap.read()
            if not ok:
                time.sleep(0.01)
                continue
            with self._cv:
                self._frame, self._at = frame, time.monotonic()
                self._seq += 1
                self._cv.notify_all()

    @property
    def age_s(self) -> float:
        return time.monotonic() - self._at if self._at else float("inf")

    def read(self) -> tuple[bool, np.ndarray | None]:
        """The next new frame; after 1 s without one, the last frame again (the pipeline keeps
        running and the watchdog in the bridge decides what a lost link means)."""
        with self._cv:
            self._cv.wait_for(lambda: self._seq != self._taken or self._stop.is_set(), 1.0)
            self._taken = self._seq
            return self._frame is not None and not self._stop.is_set(), self._frame

    def release(self) -> None:
        self._stop.set()
        with self._cv:
            self._cv.notify_all()
        self._thread.join(2)
        self.cap.release()


class UdpH264Source(LiveStream):
    """The Tello sends raw H.264 over UDP (port 11111) once it gets `streamon`."""

    def __init__(self, port: int = 11111, first_frame_timeout_s: float = 10.0):
        super().__init__(
            f"udp://0.0.0.0:{port}?overrun_nonfatal=1&fifo_size=5000000",
            f"the drone on UDP {port}",
            first_frame_timeout_s,
            hint="Windows firewall?",
        )
