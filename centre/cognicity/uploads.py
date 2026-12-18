"""Uploaded videos: the operator drops a clip on the dashboard and picks which camera it stands
for. The clip goes through the same edge pipeline as a live camera (detector on the NPU,
tracker, rules), so its events reach the incident workflow exactly like camera events.

The API stores the file under the shared media root and sends the edge box a job over MQTT.
The edge reads the file from the shared folder, or downloads it from `media_url` when it does
not share the folder (a real site would use object storage). Job progress comes back on
MQTT; the worker passes it to `on_status`. Video never travels over MQTT.
"""

import logging
import re
import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import BinaryIO
from uuid import uuid4

from psycopg.types.json import Jsonb

from cognicity import bus, db, geo
from cognicity.config import get_settings
from contracts import EdgeJob, JobStatus, edge_jobs_topic

log = logging.getLogger("centre.uploads")

VIDEO_SUFFIXES = {".mp4", ".mov", ".avi", ".mkv", ".webm"}
JOB_COLS = (
    "job_id, kind, camera_id, file_name, path, requested_by, state, progress, status, created_at, updated_at"
)


# the edge reports progress every second while it works; a running job silent this long means the
# edge box stopped (crash, restart, network). Shown as failed on read, not written, so a late real
# status from the edge still wins.
STALE_S = 120


def _row(r: tuple) -> dict:
    job = dict(zip([c.strip() for c in JOB_COLS.split(",")], r, strict=True))
    if job["state"] == "running" and (datetime.now(UTC) - job["updated_at"]).total_seconds() > STALE_S:
        job["state"] = "failed"
        job["status"] = {
            **(job["status"] or {}),
            "error": "the edge box stopped reporting; upload the clip again",
        }
    return job


class UploadError(RuntimeError):
    def __init__(self, message: str, status: int = 422):
        super().__init__(message)
        self.status = status


def profiles() -> list[dict]:
    """Cameras an uploaded clip can stand for (each has a camera profile on the edge box)."""
    city = geo.city()
    out = []
    for c in city["cameras"]:
        if not c.get("upload_profile"):
            continue
        loc = city["locations"].get(c["location"], {})
        out.append({**c, "location_name": loc.get("name")})
    return out


def _safe_name(name: str) -> str:
    stem, suffix = Path(name).stem, Path(name).suffix.lower()
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", stem).strip("._")[:60] or "clip"
    return stem + suffix


def create(file_name: str, data: BinaryIO, camera_id: str, operator: str | None) -> dict:
    s = get_settings()
    camera = next((c for c in profiles() if c["id"] == camera_id), None)
    if camera is None:
        raise UploadError(f"no camera profile {camera_id!r} for uploads")
    if Path(file_name).suffix.lower() not in VIDEO_SUFFIXES:
        raise UploadError(f"not a video file ({', '.join(sorted(VIDEO_SUFFIXES))})")
    job_id = f"U-{uuid4().hex[:8]}"
    rel = Path("uploads") / job_id / _safe_name(file_name)
    dest = Path(s.media_root) / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    limit = s.upload_max_mb * 1024 * 1024
    written = 0
    with dest.open("wb") as out:
        while chunk := data.read(1024 * 1024):
            written += len(chunk)
            if written > limit:
                out.close()
                shutil.rmtree(dest.parent, ignore_errors=True)
                raise UploadError(f"file is larger than {s.upload_max_mb} MB", 413)
            out.write(chunk)
    if written == 0:
        shutil.rmtree(dest.parent, ignore_errors=True)
        raise UploadError("empty file")

    with db.pool(s.database_url).connection() as conn:
        conn.execute(
            "INSERT INTO edge_jobs (job_id, camera_id, file_name, path, requested_by) VALUES (%s, %s, %s, %s, %s)",
            (job_id, camera_id, file_name[:200], rel.as_posix(), operator),
        )
    job = EdgeJob(
        job_id=job_id,
        camera_id=camera_id,
        path=rel.as_posix(),
        media_url=f"{s.public_url.rstrip('/')}/media/{rel.as_posix()}",
        requested_by=operator,
    )
    try:
        # QoS 1 to a persistent edge session: if the edge box is offline the job waits at the broker
        bus.publish(edge_jobs_topic(camera.get("edge_site", "edge-win-01")), job.model_dump_json())
    except bus.BusError as e:
        on_status(JobStatus(job_id=job_id, state="failed", error=str(e)))
        raise UploadError(str(e), 503) from e
    log.info("%s: %s (%.1f MB) as %s", job_id, file_name, written / 1e6, camera_id)
    return get(job_id)


def on_status(js: JobStatus) -> None:
    s = get_settings()
    status = {k: v for k, v in js.model_dump(mode="json").items() if k not in ("job_id", "state", "progress")}
    with db.pool(s.database_url).connection() as conn:
        # a late "running" must not overwrite "done" (messages from one job can arrive out of order
        # only across reconnects, but the guard is cheap)
        conn.execute(
            """UPDATE edge_jobs SET state = %s, progress = %s, status = status || %s, updated_at = now()
               WHERE job_id = %s AND state NOT IN ('done', 'failed')""",
            (
                js.state,
                js.progress,
                Jsonb({k: v for k, v in status.items() if v not in (None, {})}),
                js.job_id,
            ),
        )


def get(job_id: str) -> dict:
    s = get_settings()
    with db.pool(s.database_url).connection() as conn:
        r = conn.execute(f"SELECT {JOB_COLS} FROM edge_jobs WHERE job_id = %s", (job_id,)).fetchone()
    if not r:
        raise UploadError(f"unknown job {job_id}", 404)
    return _row(r)


def recent(limit: int = 20) -> list[dict]:
    s = get_settings()
    with db.pool(s.database_url).connection() as conn:
        rows = conn.execute(
            f"SELECT {JOB_COLS} FROM edge_jobs ORDER BY created_at DESC LIMIT %s", (limit,)
        ).fetchall()
    return [_row(r) for r in rows]
