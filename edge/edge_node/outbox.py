"""Durable outbox: events wait on disk until the broker has acknowledged them.

Two files per camera:
- `outbox.jsonl`  append-only, one CityEvent per line, fsynced on every write
- `outbox.cursor` byte offset up to which the broker has acknowledged every line

A line is acknowledged only after the broker's PUBACK (MQTT QoS 1). If the edge
crashes in between, the line is sent again on the next start; the centre stores
each event_id once, so a resend is harmless. One edge process per camera.
"""

import os
import threading
from pathlib import Path


class Outbox:
    def __init__(self, directory: Path):
        directory.mkdir(parents=True, exist_ok=True)
        self.path = directory / "outbox.jsonl"
        self.cursor_path = directory / "outbox.cursor"
        self._lock = threading.Lock()
        self.cursor = int(self.cursor_path.read_text()) if self.cursor_path.exists() else 0
        self._repair_tail()
        self._compact()

    def append(self, line: str) -> None:
        with self._lock, self.path.open("ab") as f:
            f.write(line.encode("utf-8") + b"\n")
            f.flush()
            os.fsync(f.fileno())

    def peek(self) -> tuple[str, int] | None:
        """The oldest unacknowledged line and the offset just after it, or None."""
        with self._lock:
            if not self.path.exists():
                return None
            with self.path.open("rb") as f:
                f.seek(self.cursor)
                raw = f.readline()
        if not raw.endswith(b"\n"):
            return None
        return raw.decode("utf-8").rstrip("\r\n"), self.cursor + len(raw)

    def ack(self, end: int) -> None:
        with self._lock:
            self.cursor = end
            tmp = self.cursor_path.with_suffix(".tmp")
            tmp.write_text(str(end))
            os.replace(tmp, self.cursor_path)  # atomic: the cursor is never half-written

    def pending(self) -> int:
        with self._lock:
            if not self.path.exists():
                return 0
            with self.path.open("rb") as f:
                f.seek(self.cursor)
                return sum(1 for raw in f if raw.endswith(b"\n"))

    def _repair_tail(self) -> None:
        """Drop a half-written last line left by a crash mid-write (it was never sent)."""
        if not self.path.exists():
            return
        data = self.path.read_bytes()
        if data and not data.endswith(b"\n"):
            self.path.write_bytes(data[: data.rfind(b"\n") + 1])

    def _compact(self) -> None:
        """At start-up, if everything was acknowledged, start a fresh file."""
        size = self.path.stat().st_size if self.path.exists() else 0
        if self.cursor >= size:
            self.path.unlink(missing_ok=True)
            self.ack(0)
