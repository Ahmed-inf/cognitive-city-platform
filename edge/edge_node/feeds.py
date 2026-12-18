"""Live annotated video for the dashboard, as MJPEG over HTTP from the edge box.

    GET /feeds                 running streams (JSON)
    GET /feeds/<id>.mjpg       multipart/x-mixed-replace JPEG stream (an <img> tag plays it)

MJPEG is the simplest thing a browser shows with no player and no media server. It costs
bandwidth, so it stays on the local network (KB-03 14.3: live drone video stays within the city
network) and binds to localhost unless told otherwise. A production site would publish
WebRTC or RTSP through a media server (e.g. MediaMTX) instead; the pipeline would not change.
"""

import json
import logging
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import cv2
import numpy as np

log = logging.getLogger("edge.feeds")
BOUNDARY = "frame"


class FrameHub:
    """Newest JPEG per stream. Producers call put(); every viewer waits on the condition."""

    def __init__(self, max_width: int = 960, quality: int = 70):
        self.max_width, self.quality = max_width, quality
        self._frames: dict[str, tuple[int, bytes, float]] = {}
        self._cv = threading.Condition()

    def put(self, stream: str, frame: np.ndarray) -> None:
        h, w = frame.shape[:2]
        if w > self.max_width:
            frame = cv2.resize(
                frame, (self.max_width, round(h * self.max_width / w)), interpolation=cv2.INTER_AREA
            )
        ok, jpg = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, self.quality])
        if not ok:
            return
        with self._cv:
            seq = self._frames.get(stream, (0, b"", 0.0))[0] + 1
            self._frames[stream] = (seq, jpg.tobytes(), time.time())
            self._cv.notify_all()

    def end(self, stream: str) -> None:
        with self._cv:
            self._frames.pop(stream, None)
            self._cv.notify_all()

    def wait(self, stream: str, after: int, timeout: float = 5.0) -> tuple[int, bytes] | None:
        with self._cv:
            self._cv.wait_for(lambda: self._frames.get(stream, (after,))[0] != after, timeout)
            got = self._frames.get(stream)
        return (got[0], got[1]) if got and got[0] != after else None

    def streams(self) -> dict[str, float]:
        with self._cv:
            return {k: v[2] for k, v in self._frames.items()}


def serve(hub: FrameHub, host: str = "127.0.0.1", port: int = 8091) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):  # quiet: one line per viewer is enough
            log.debug(fmt, *args)

        def do_GET(self):
            path = self.path.split("?")[0]
            if path in ("/feeds", "/feeds/"):
                body = json.dumps(hub.streams()).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if not (path.startswith("/feeds/") and path.endswith(".mjpg")):
                self.send_error(404)
                return
            stream = path[len("/feeds/") : -len(".mjpg")]
            self.send_response(200)
            self.send_header("Content-Type", f"multipart/x-mixed-replace; boundary={BOUNDARY}")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            seq, idle_since = 0, time.monotonic()
            try:
                while True:
                    got = hub.wait(stream, seq)
                    if got is None:
                        if time.monotonic() - idle_since > 30:  # stream ended: let the browser go
                            return
                        continue
                    seq, jpg = got
                    idle_since = time.monotonic()
                    self.wfile.write(
                        f"--{BOUNDARY}\r\nContent-Type: image/jpeg\r\nContent-Length: {len(jpg)}\r\n\r\n".encode()
                    )
                    self.wfile.write(jpg + b"\r\n")
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                return

    srv = ThreadingHTTPServer((host, port), Handler)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, name="feed-server", daemon=True).start()
    log.info("live feeds on http://%s:%d/feeds", host, port)
    return srv
