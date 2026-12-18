"""Liveness for the processes that serve no HTTP: the MQTT worker and the agent runner.

While its loops are healthy a process touches a file; Kubernetes (and compose) run

    python -m cognicity.health worker 120

and restart the process when the file is older than the limit in seconds. The API has /healthz.
"""

import os
import sys
import tempfile
import time
from pathlib import Path


def path(role: str) -> Path:
    return Path(os.getenv("HEARTBEAT_DIR") or tempfile.gettempdir()) / f"cognicity-{role}.alive"


def beat(role: str) -> None:
    path(role).touch()


def age(role: str) -> float:
    try:
        return time.time() - path(role).stat().st_mtime
    except FileNotFoundError:
        return float("inf")


if __name__ == "__main__":
    role, limit = sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 60.0
    a = age(role)
    print(f"{role}: last heartbeat {a:.0f} s ago (limit {limit:.0f} s)")
    sys.exit(0 if a <= limit else 1)
