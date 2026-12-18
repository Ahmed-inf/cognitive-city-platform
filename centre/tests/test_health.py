"""Liveness: the heartbeat file, its probe, and runner threads that outlive a database outage."""

import os
import subprocess
import sys
import threading

from cognicity import health, incidents
from cognicity.runner import Runner


def test_heartbeat_age_and_probe(tmp_path, monkeypatch):
    monkeypatch.setenv("HEARTBEAT_DIR", str(tmp_path))
    assert health.age("agents") == float("inf")
    health.beat("agents")
    assert health.age("agents") < 5

    def probe(role: str) -> int:
        cmd = [sys.executable, "-m", "cognicity.health", role, "60"]
        env = {**os.environ, "HEARTBEAT_DIR": str(tmp_path)}
        return subprocess.run(cmd, env=env, capture_output=True, check=False).returncode

    assert probe("agents") == 0
    assert probe("worker") == 1  # never beat
    os.utime(health.path("agents"), (0, 0))  # a heartbeat from 1970
    assert probe("agents") == 1


class _Stop(threading.Event):
    """A stop event whose waits return at once, so retry delays do not slow the test."""

    def wait(self, timeout=None):
        return self.is_set()


def _runner() -> Runner:
    r = Runner.__new__(Runner)  # no graph: these tests never get as far as running one
    r.stop = _Stop()
    return r


def test_a_database_error_while_claiming_does_not_end_the_runner_thread(monkeypatch):
    r = _runner()
    calls = []

    def claim():
        calls.append(1)
        if len(calls) < 3:
            raise ConnectionError("database unreachable")
        r.stop.set()

    monkeypatch.setattr(incidents, "claim_job", claim)
    r.work()  # returns only because the stop event was set, after two failed claims
    assert len(calls) == 3


def test_a_failed_job_whose_failure_cannot_be_recorded_does_not_end_the_thread(monkeypatch):
    r = _runner()
    jobs = iter([{"job_id": "J-1", "incident_id": "INC-1", "kind": "run"}])

    def claim():
        job = next(jobs, None)
        if job is None:
            r.stop.set()
        return job

    def down(*_a, **_k):
        raise ConnectionError("database unreachable")

    monkeypatch.setattr(incidents, "claim_job", claim)
    monkeypatch.setattr(incidents, "finish_job", down)
    monkeypatch.setattr(incidents, "trace", down)
    monkeypatch.setattr(r, "handle", down, raising=False)
    r.work()
    assert r.stop.is_set()


def test_the_approval_timeout_sweep_survives_a_database_error(monkeypatch):
    r = _runner()
    rounds = []

    def sweep(_timeout):
        rounds.append(1)
        if len(rounds) == 3:
            r.stop.set()
        raise ConnectionError("database unreachable")

    monkeypatch.setattr(r, "_time_out_approvals", sweep, raising=False)
    r.sweep_timeouts()
    assert len(rounds) == 3
