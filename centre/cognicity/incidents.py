"""Events -> incidents (the correlator), the job queue, and the audit trace.

Correlation is code, not a model (KB-01 §2.3): a trigger event joins an open incident
that has an event within 600 m and 15 minutes of it; otherwise it opens a new one.
Context events (traffic counts, sensor readings, heartbeats) are stored but never open
an incident; the Investigation agent reads them through its tools.
"""

import logging
import socket
from datetime import timedelta

from psycopg.types.json import Jsonb

from cognicity import db, geo
from cognicity.agents.models import SEVERITY_ORDER
from cognicity.config import get_settings
from contracts import CityEvent, is_trigger

log = logging.getLogger("centre.incidents")

OPEN = ("new", "analysing", "awaiting_approval", "resuming", "active")
CORRELATION_LOCK = 7_001  # advisory lock id: one correlation at a time across all replicas
CLAIM_LOCK = 7_002


def ingest_event(ev: CityEvent) -> tuple[bool, str | None]:
    """Store an event; if it is a trigger, attach it to an incident and queue an analysis.
    Used by both the MQTT worker and the HTTP API. Returns (newly stored, incident_id).

    One transaction: if the process dies half-way nothing is kept, the broker redelivers and
    the retry does both steps. A redelivered event that is already attached is a no-op."""
    s = get_settings()
    with db.pool(s.database_url).connection() as conn, conn.transaction():
        stored = db.insert_event_on(conn, ev)
        if not is_trigger(ev.event_type):
            return stored, None
        row = conn.execute(
            "SELECT incident_id FROM incident_events WHERE event_id = %s", (ev.event_id,)
        ).fetchone()
        if row:
            return stored, row[0]
        return stored, _correlate(conn, ev)


def _correlate(conn, ev: CityEvent) -> str:
    """Join the nearest open incident with an event within 600 m and 15 min, or open one.
    The advisory lock serialises correlation across replicas, so two events of the same
    crash arriving at the same moment cannot open two incidents."""
    s = get_settings()
    window = timedelta(minutes=s.correlate_window_min)
    conn.execute("SELECT pg_advisory_xact_lock(%s)", (CORRELATION_LOCK,))
    rows = conn.execute(
        """SELECT ie.incident_id, e.lat, e.lon
           FROM incidents i JOIN incident_events ie USING (incident_id) JOIN events e USING (event_id)
           WHERE i.status = ANY(%s) AND e.ts BETWEEN %s AND %s""",
        (list(OPEN), ev.timestamp - window, ev.timestamp + window),
    ).fetchall()
    near = [
        (dist, iid)
        for iid, lat, lon in rows
        if (dist := geo.distance_m(ev.location.lat, ev.location.lon, lat, lon)) <= s.correlate_radius_m
    ]
    if near:
        incident_id = min(near)[1]
    else:
        # Name the incident after the city's named place (same name in every message and both
        # languages), unless the nearest one is too far away to describe it
        loc = geo.location(ev.location_id) or geo.nearest_location(ev.location.lat, ev.location.lon)
        if geo.distance_m(ev.location.lat, ev.location.lon, loc["lat"], loc["lon"]) > 1000:
            loc = {"id": None, "name": ev.location_name or f"{ev.location.lat:.4f}, {ev.location.lon:.4f}"}
        incident_id = "INC-" + str(conn.execute("SELECT nextval('incident_seq')").fetchone()[0])
        conn.execute(
            """INSERT INTO incidents (incident_id, lat, lon, location_id, location_name)
               VALUES (%s, %s, %s, %s, %s)""",
            (incident_id, ev.location.lat, ev.location.lon, loc["id"], loc["name"]),
        )
        log.info("opened %s at %s from %s", incident_id, loc["id"], ev.event_id)
    conn.execute(
        "INSERT INTO incident_events (incident_id, event_id) VALUES (%s, %s) ON CONFLICT DO NOTHING",
        (incident_id, ev.event_id),
    )
    conn.execute("UPDATE incidents SET updated_at = now() WHERE incident_id = %s", (incident_id,))
    _queue_run(conn, incident_id, s.run_debounce_s)
    return incident_id


def _queue_run(conn, incident_id: str, debounce_s: float) -> None:
    """One queued analysis per incident; more evidence pushes its start back a little."""
    conn.execute(
        """INSERT INTO jobs (incident_id, kind, not_before) VALUES (%s, 'run', now() + make_interval(secs => %s))
           ON CONFLICT (incident_id) WHERE status = 'queued' AND kind = 'run'
           DO UPDATE SET not_before = EXCLUDED.not_before""",
        (incident_id, debounce_s),
    )


def decide(incident_id: str, decision: dict) -> int | None:
    """Record a duty-officer decision (or a timeout) exactly once: only an incident that is still
    waiting moves on, so a late click and the timeout sweeper cannot both resume it.
    Returns the run that will resume, or None if nothing was waiting."""
    s = get_settings()
    with db.pool(s.database_url).connection() as conn, conn.transaction():
        row = conn.execute(
            """UPDATE incidents SET status = 'resuming', updated_at = now()
               WHERE incident_id = %s AND status = 'awaiting_approval' RETURNING current_run""",
            (incident_id,),
        ).fetchone()
        if row is None:
            return None
        conn.execute(
            "INSERT INTO jobs (incident_id, kind, payload) VALUES (%s, 'resume', %s)",
            (incident_id, Jsonb({"run": row[0], "decision": decision})),
        )
    return row[0]


WORKER_ID = socket.gethostname()


def claim_job() -> dict | None:
    """Claim the oldest ready job whose incident is not being worked on by anyone. A running job
    whose lease ran out (its worker died) or was handed back at shutdown counts as ready."""
    s = get_settings()
    with db.pool(s.database_url).connection() as conn, conn.transaction():
        conn.execute("SELECT pg_advisory_xact_lock(%s)", (CLAIM_LOCK,))
        row = conn.execute(
            """UPDATE jobs SET status = 'running', claimed_by = %(me)s, claimed_at = now(), attempts = attempts + 1
               WHERE job_id = (
                   SELECT j.job_id FROM jobs j
                   WHERE ((j.status = 'queued' AND j.not_before <= now())
                          OR (j.status = 'running'
                              AND (j.claimed_at IS NULL OR j.claimed_at < now() - make_interval(secs => %(lease)s))))
                     AND j.attempts < %(tries)s
                     AND NOT EXISTS (SELECT 1 FROM jobs r WHERE r.incident_id = j.incident_id AND r.job_id <> j.job_id
                                     AND r.status = 'running'
                                     AND r.claimed_at > now() - make_interval(secs => %(lease)s))
                   ORDER BY j.not_before FOR UPDATE SKIP LOCKED LIMIT 1)
               RETURNING job_id, incident_id, kind, payload, attempts""",
            {"me": WORKER_ID, "lease": s.job_lease_s, "tries": s.job_max_attempts},
        ).fetchone()
    if row is None:
        return None
    return {"job_id": row[0], "incident_id": row[1], "kind": row[2], "payload": row[3], "attempts": row[4]}


def release_jobs(worker_id: str = WORKER_ID) -> int:
    """At shutdown: hand back the jobs this worker could not finish, so the next worker takes them
    at once instead of waiting for the lease to run out."""
    s = get_settings()
    with db.pool(s.database_url).connection() as conn:
        return conn.execute(
            "UPDATE jobs SET claimed_at = NULL WHERE status = 'running' AND claimed_by = %s", (worker_id,)
        ).rowcount


def finish_job(job_id: int, error: str | None = None) -> None:
    s = get_settings()
    with db.pool(s.database_url).connection() as conn:
        conn.execute(
            "UPDATE jobs SET status = %s, finished_at = now(), error = %s WHERE job_id = %s",
            ("failed" if error else "done", error, job_id),
        )


def approval_timeouts(timeout_s: float) -> list[str]:
    """KB-02 §5.3: incidents whose approval request has waited longer than the timeout."""
    s = get_settings()
    with db.pool(s.database_url).connection() as conn:
        rows = conn.execute(
            """SELECT incident_id FROM incidents
               WHERE status = 'awaiting_approval' AND approval_requested_at < now() - make_interval(secs => %s)""",
            (timeout_s,),
        ).fetchall()
    return [r[0] for r in rows]


# --- incident records ----------------------------------------------------------------------


def start_run(incident_id: str) -> tuple[int, dict, list[dict]] | None:
    """Bump the run counter (older runs become superseded) and load the incident and its events.
    None if the incident was closed, rejected or archived while the job waited: a closed
    incident is never reopened by a queued analysis."""
    s = get_settings()
    with db.pool(s.database_url).connection() as conn, conn.transaction():
        row = conn.execute(
            """UPDATE incidents SET current_run = current_run + 1, status = 'analysing', updated_at = now(),
                      approval = NULL, approval_requested_at = NULL
               WHERE incident_id = %s AND status = ANY(%s) RETURNING current_run""",
            (incident_id, list(OPEN)),
        ).fetchone()
        if row is None:
            return None
        run = row[0]
        inc = load(conn, incident_id)
        events = [
            r[0]
            for r in conn.execute(
                """SELECT e.body FROM incident_events ie JOIN events e USING (event_id)
                   WHERE ie.incident_id = %s ORDER BY e.ts""",
                (incident_id,),
            ).fetchall()
        ]
    return run, inc, events


def load(conn, incident_id: str) -> dict:
    row = conn.execute(
        """SELECT incident_id, status, created_at, updated_at, lat, lon, location_id, location_name, incident_type,
                  severity, confidence, manual_review, current_run, approval, report
           FROM incidents WHERE incident_id = %s""",
        (incident_id,),
    ).fetchone()
    if row is None:
        raise KeyError(incident_id)
    keys = (
        "incident_id",
        "status",
        "created_at",
        "updated_at",
        "lat",
        "lon",
        "location_id",
        "location_name",
        "incident_type",
        "severity",
        "confidence",
        "manual_review",
        "current_run",
        "approval",
        "report",
    )
    return dict(zip(keys, row, strict=True))


def update(incident_id: str, run: int, **fields) -> bool:
    """Write fields only if `run` is still the current run (a superseded run must not overwrite)
    and the incident was not archived meanwhile (a run finishing after a demo reset must not
    bring the incident back, or the next replay's alerts would join it)."""
    if not fields:
        return True
    s = get_settings()
    cols = ", ".join(f"{k} = %s" for k in fields)
    vals = [Jsonb(v) if isinstance(v, (dict, list)) else v for v in fields.values()]
    with db.pool(s.database_url).connection() as conn:
        cur = conn.execute(
            f"""UPDATE incidents SET {cols}, updated_at = now()
                WHERE incident_id = %s AND current_run = %s AND status <> 'archived'""",
            (*vals, incident_id, run),
        )
        return cur.rowcount == 1


def trace(incident_id: str, run: int, node: str, kind: str, payload: dict) -> None:
    s = get_settings()
    with db.pool(s.database_url).connection() as conn:
        conn.execute(
            "INSERT INTO trace (incident_id, run, node, kind, payload) VALUES (%s, %s, %s, %s, %s)",
            (incident_id, run, node, kind, Jsonb(payload)),
        )


def prior_observations(incident_id: str) -> dict[str, dict]:
    """Perception results from earlier runs: each event is read once, even if the incident is re-analysed."""
    s = get_settings()
    with db.pool(s.database_url).connection() as conn:
        rows = conn.execute(
            "SELECT payload FROM trace WHERE incident_id = %s AND kind = 'observation' ORDER BY id",
            (incident_id,),
        ).fetchall()
    return {r[0]["event_id"]: r[0] for r in rows}


def prior_dispatches(incident_id: str, run: int) -> set[str]:
    """Responders already alerted by an earlier run (they are not alerted twice)."""
    s = get_settings()
    with db.pool(s.database_url).connection() as conn:
        rows = conn.execute(
            """SELECT DISTINCT payload->>'recipient' FROM trace
               WHERE incident_id = %s AND run < %s AND node = 'dispatch' AND kind = 'message'""",
            (incident_id, run),
        ).fetchall()
    return {r[0] for r in rows}


def recent_alerts(limit: int = 40) -> list[dict]:
    """Alerts for the console: trigger events with the incident each one joined. Events of archived
    (demo) incidents are left out, like everywhere else in the operational picture."""
    s = get_settings()
    with db.pool(s.database_url).connection() as conn:
        rows = conn.execute(
            """SELECT e.body, ie.incident_id, i.status
               FROM events e
               LEFT JOIN incident_events ie USING (event_id)
               LEFT JOIN incidents i USING (incident_id)
               WHERE e.is_trigger AND i.status IS DISTINCT FROM 'archived'
               ORDER BY e.ts DESC LIMIT %s""",
            (limit,),
        ).fetchall()
    return [{**r[0], "incident_id": r[1], "incident_status": r[2]} for r in rows]


def prior_recipients(incident_id: str, run: int) -> dict[str, int]:
    """Agencies sent a message in an earlier run (dispatch, notification or approved message),
    with the first run that alerted them; drafts never sent are not counted."""
    s = get_settings()
    with db.pool(s.database_url).connection() as conn:
        rows = conn.execute(
            """SELECT payload->>'recipient', min(run) FROM trace
               WHERE incident_id = %s AND run < %s AND kind = 'message'
                 AND payload->>'sent_at' IS NOT NULL
               GROUP BY 1""",
            (incident_id, run),
        ).fetchall()
    return {r[0]: r[1] for r in rows}


def prior_approvals(incident_id: str, run: int) -> dict[tuple[str, str], str]:
    """Actions a person approved in an earlier run: (kind, responder) -> highest severity approved."""
    s = get_settings()
    with db.pool(s.database_url).connection() as conn:
        rows = conn.execute(
            """SELECT payload->'actions' FROM trace
               WHERE incident_id = %s AND run < %s AND node = 'release' AND kind = 'approved'""",
            (incident_id, run),
        ).fetchall()
    out: dict[tuple[str, str], str] = {}
    for (actions,) in rows:
        for a in actions or []:
            key, sev = (a["kind"], a["responder"]), a["severity"]
            if key not in out or SEVERITY_ORDER.index(sev) > SEVERITY_ORDER.index(out[key]):
                out[key] = sev
    return out


def run_stats(incident_id: str, run: int) -> dict:
    s = get_settings()
    with db.pool(s.database_url).connection() as conn:
        rows = conn.execute(
            "SELECT payload FROM trace WHERE incident_id = %s AND run = %s AND kind = 'llm_call'",
            (incident_id, run),
        ).fetchall()
    calls = [r[0] for r in rows]
    return {
        "calls": len(calls),
        "failed": sum(not c["ok"] for c in calls),
        "seconds": round(sum(c["latency_ms"] for c in calls) / 1000, 1),
        "input_tokens": sum(c["input_tokens"] for c in calls),
        "output_tokens": sum(c["output_tokens"] for c in calls),
        "models": sorted({c["model"] for c in calls if c["ok"]}),
    }


def close_all_open() -> int:
    """Test and demo harness only (KB-05 §4.5: in operation, a person closes incidents). Marked
    'archived', not 'closed', so a replay does not see the previous replay as a real nearby incident."""
    s = get_settings()
    with db.pool(s.database_url).connection() as conn:
        return conn.execute(
            "UPDATE incidents SET status = 'archived', updated_at = now() WHERE status = ANY(%s)",
            (list(OPEN),),
        ).rowcount


# --- reads for the API and the tools -------------------------------------------------------


def list_incidents(limit: int = 50) -> list[dict]:
    s = get_settings()
    with db.pool(s.database_url).connection() as conn:
        rows = conn.execute(
            """SELECT incident_id, status, created_at, updated_at, location_id, location_name, incident_type,
                      severity, confidence, manual_review, current_run,
                      (SELECT count(*) FROM incident_events ie WHERE ie.incident_id = i.incident_id), lat, lon
               FROM incidents i ORDER BY updated_at DESC LIMIT %s""",
            (limit,),
        ).fetchall()
    keys = (
        "incident_id",
        "status",
        "created_at",
        "updated_at",
        "location_id",
        "location_name",
        "incident_type",
        "severity",
        "confidence",
        "manual_review",
        "current_run",
        "events",
        "lat",
        "lon",
    )
    return [dict(zip(keys, r, strict=True)) for r in rows]


def detail(incident_id: str) -> dict:
    s = get_settings()
    with db.pool(s.database_url).connection() as conn:
        inc = load(conn, incident_id)
        inc["events"] = [
            r[0]
            for r in conn.execute(
                """SELECT e.body FROM incident_events ie JOIN events e USING (event_id)
                   WHERE ie.incident_id = %s ORDER BY e.ts""",
                (incident_id,),
            ).fetchall()
        ]
    return inc


def get_trace(incident_id: str, run: int | None = None) -> list[dict]:
    s = get_settings()
    q = "SELECT id, run, node, kind, payload, at FROM trace WHERE incident_id = %s"
    args: list = [incident_id]
    if run is not None:
        q += " AND run = %s"
        args.append(run)
    with db.pool(s.database_url).connection() as conn:
        rows = conn.execute(q + " ORDER BY id", args).fetchall()
    return [{"id": r[0], "run": r[1], "node": r[2], "kind": r[3], "payload": r[4], "at": r[5]} for r in rows]


def incidents_near(lat: float, lon: float, since, until, radius_m: float, exclude: str | None) -> list[dict]:
    """Other incidents near a point that were open at some time in [since, until], nearest first.
    Recently closed ones count too: a cleared crash can still have a queue behind it."""
    s = get_settings()
    with db.pool(s.database_url).connection() as conn:
        rows = conn.execute(
            """SELECT i.incident_id, i.status, i.incident_type, i.severity, i.location_name, i.lat, i.lon, i.created_at,
                      (SELECT count(*) FROM incident_events ie WHERE ie.incident_id = i.incident_id)
               FROM incidents i
               WHERE i.incident_id IS DISTINCT FROM %s AND i.status <> 'archived'
                 AND i.created_at <= %s AND i.updated_at >= %s""",
            (exclude, until, since),
        ).fetchall()
    out = []
    for iid, status, typ, sev, name, la, lo, created, n in rows:
        dist = geo.distance_m(lat, lon, la, lo)
        if dist <= radius_m:
            out.append(
                {
                    "incident_id": iid,
                    "status": status,
                    "type": typ,
                    "severity": sev,
                    "location_name": name,
                    "lat": la,
                    "lon": lo,
                    "distance_m": dist,
                    "created_at": created,
                    "events": n,
                }
            )
    return sorted(out, key=lambda r: r["distance_m"])


def incident_of(event_ids: list[str]) -> dict[str, str]:
    """event_id -> incident_id for the events that belong to an incident."""
    if not event_ids:
        return {}
    s = get_settings()
    with db.pool(s.database_url).connection() as conn:
        rows = conn.execute(
            "SELECT event_id, incident_id FROM incident_events WHERE event_id = ANY(%s)", (event_ids,)
        ).fetchall()
    return dict(rows)


def events_near(lat: float, lon: float, since, until, radius_m: float, exclude: set[str]) -> list[dict]:
    s = get_settings()
    with db.pool(s.database_url).connection() as conn:
        rows = conn.execute(
            # events of archived incidents (demo replays) are out of the operational picture
            """SELECT body, lat, lon FROM events e
               WHERE ts BETWEEN %s AND %s
                 AND NOT EXISTS (SELECT 1 FROM incident_events ie JOIN incidents i USING (incident_id)
                                 WHERE ie.event_id = e.event_id AND i.status = 'archived')
               ORDER BY ts""",
            (since, until),
        ).fetchall()
    return [
        b
        for b, la, lo in rows
        if b["event_id"] not in exclude and geo.distance_m(lat, lon, la, lo) <= radius_m
    ]
