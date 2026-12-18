"""Every hand-written query run once against the real schema (skipped when Postgres is not up).

The unit tests replace the stores with fakes, so a wrong column name only shows up live: this is
how `incidents_near` asking for `i.type` (the column is `incident_type`) was caught.
"""

import time
from datetime import UTC, datetime, timedelta

import psycopg
import pytest

from cognicity import db, incidents, rag
from cognicity.config import get_settings


def _db_up() -> bool:
    try:
        with psycopg.connect(get_settings().database_url, connect_timeout=2) as conn:
            return conn.execute("SELECT to_regclass('kb_terms')").fetchone()[0] is not None
    except psycopg.Error:
        return False


pytestmark = pytest.mark.skipif(not _db_up(), reason="needs the migrated Postgres (docker compose up)")

NOW = datetime.now(UTC)


def test_incident_queries_run():
    assert isinstance(incidents.incidents_near(24.74, 46.66, NOW - timedelta(days=30), NOW, 3000, None), list)
    assert isinstance(incidents.incident_of(["no-such-event"]), dict)
    assert isinstance(incidents.events_near(24.74, 46.66, NOW - timedelta(hours=1), NOW, 1000, set()), list)


def _kb_loaded() -> bool:
    with psycopg.connect(get_settings().database_url, connect_timeout=2) as conn:
        return conn.execute("SELECT EXISTS (SELECT 1 FROM kb_terms)").fetchone()[0]


@pytest.mark.skipif(
    not _db_up() or not _kb_loaded(), reason="needs the knowledge base (rag ingest, or ci_seed_kb.py in CI)"
)
def test_bm25_ranks_the_clause_with_the_rare_term():
    from cognicity import db

    with db.pool(get_settings().database_url).connection() as conn:
        top = rag._bm25(conn, "PM10 visibility hazard micrograms", 5)
    assert top and top[0] == "KB-03 §3.4"


def _test_incident(conn) -> str:
    iid = f"INC-T{datetime.now(UTC).strftime('%H%M%S%f')}"
    conn.execute(
        "INSERT INTO incidents (incident_id, status, lat, lon, location_id) VALUES (%s, 'archived', 24.74, 46.66, 'INT-A')",
        (iid,),
    )
    return iid


def test_flight_record_follows_the_bridge_and_ignores_late_messages():
    from cognicity import db, drone
    from contracts import DroneStatus

    s = get_settings()
    drone_id = "drone-test"
    with db.pool(s.database_url).connection() as conn:
        iid = _test_incident(conn)
        conn.execute("DELETE FROM drone_missions WHERE drone_id = %s", (drone_id,))
        conn.execute(
            "INSERT INTO drone_missions (mission_id, drone_id, incident_id, lat, lon, requested_by) "
            "VALUES ('M-test1', %s, %s, 24.74, 46.66, 'tester')",
            (drone_id, iid),
        )
    for state, extra in [
        ("taking_off", {}),
        ("on_scene", {"verdict_event_id": "evt-test"}),
        ("landed", {"message": "60 s flight limit reached"}),
        ("on_scene", {}),  # late: must not reopen a finished flight
    ]:
        drone.on_status(
            DroneStatus(drone_id=drone_id, state=state, mission_id="M-test1", mode="replay", **extra)
        )
    m = drone.get_mission("M-test1")
    assert m["state"] == "landed"
    assert m["took_off_at"] is not None and m["landed_at"] is not None
    assert m["verdict_event_id"] == "evt-test"
    # the bridge going offline fails any flight still open
    with db.pool(s.database_url).connection() as conn:
        conn.execute(
            "INSERT INTO drone_missions (mission_id, drone_id, lat, lon, requested_by) "
            "VALUES ('M-test2', %s, 24.74, 46.66, 'tester')",
            (drone_id,),
        )
    drone.on_status(DroneStatus(drone_id=drone_id, state="offline"))
    assert drone.get_mission("M-test2")["state"] == "failed"
    with db.pool(s.database_url).connection() as conn:
        conn.execute("DELETE FROM drone_missions WHERE drone_id = %s", (drone_id,))
        conn.execute("DELETE FROM drones WHERE drone_id = %s", (drone_id,))
        conn.execute("DELETE FROM incidents WHERE incident_id = %s", (iid,))


def test_a_running_job_the_edge_stopped_reporting_on_shows_as_failed():
    from cognicity import db, uploads
    from contracts import JobStatus

    s = get_settings()
    with db.pool(s.database_url).connection() as conn:
        conn.execute("DELETE FROM edge_jobs WHERE job_id = 'U-stale'")
        conn.execute(
            "INSERT INTO edge_jobs (job_id, camera_id, file_name, path) VALUES ('U-stale', 'cam-int-a-01', 'a.mp4', 'x')"
        )
    uploads.on_status(JobStatus(job_id="U-stale", state="running", progress=0.2))
    assert uploads.get("U-stale")["state"] == "running"
    with db.pool(s.database_url).connection() as conn:
        conn.execute(
            "UPDATE edge_jobs SET updated_at = now() - interval '10 minutes' WHERE job_id = 'U-stale'"
        )
    j = uploads.get("U-stale")
    assert j["state"] == "failed" and "stopped reporting" in j["status"]["error"]
    uploads.on_status(JobStatus(job_id="U-stale", state="running", progress=0.3))  # the edge came back
    assert uploads.get("U-stale")["state"] == "running"
    with db.pool(s.database_url).connection() as conn:
        conn.execute("DELETE FROM edge_jobs WHERE job_id = 'U-stale'")


def test_upload_status_keeps_the_final_state():
    from cognicity import db, uploads
    from contracts import JobStatus

    s = get_settings()
    with db.pool(s.database_url).connection() as conn:
        conn.execute("DELETE FROM edge_jobs WHERE job_id = 'U-test'")
        conn.execute(
            "INSERT INTO edge_jobs (job_id, camera_id, file_name, path) VALUES ('U-test', 'cam-int-a-01', 'a.mp4', 'x')"
        )
    uploads.on_status(JobStatus(job_id="U-test", state="running", progress=0.5, feed_url="http://f"))
    uploads.on_status(JobStatus(job_id="U-test", state="done", progress=1.0, clip_uri="edge/x/annotated.mp4"))
    uploads.on_status(JobStatus(job_id="U-test", state="running", progress=0.9))  # late
    j = uploads.get("U-test")
    assert j["state"] == "done" and j["progress"] == 1.0
    assert j["status"]["clip_uri"] == "edge/x/annotated.mp4" and j["status"]["feed_url"] == "http://f"
    with db.pool(s.database_url).connection() as conn:
        conn.execute("DELETE FROM edge_jobs WHERE job_id = 'U-test'")


def test_committed_changes_are_announced_on_the_city_channel():
    import json

    from cognicity import db, drone
    from contracts import DroneStatus

    s = get_settings()
    with psycopg.connect(s.database_url, autocommit=True) as listener:
        listener.execute("LISTEN city")
        drone.on_status(DroneStatus(drone_id="drone-notify-test", state="idle"))
        got = [json.loads(n.payload) for n in listener.notifies(timeout=3, stop_after=1)]
    assert got and got[0]["kind"] == "drone" and got[0]["drone"]["drone_id"] == "drone-notify-test"
    with db.pool(s.database_url).connection() as conn:
        conn.execute("DELETE FROM drones WHERE drone_id = 'drone-notify-test'")


def test_a_run_that_finishes_after_a_reset_does_not_bring_the_incident_back():
    from cognicity import db

    with db.pool(get_settings().database_url).connection() as conn:
        iid = _test_incident(conn)  # created archived, current_run 0
        run = conn.execute("SELECT current_run FROM incidents WHERE incident_id = %s", (iid,)).fetchone()[0]
    assert incidents.update(iid, run, status="active", severity="High") is False
    with db.pool(get_settings().database_url).connection() as conn:
        assert (
            conn.execute("SELECT status FROM incidents WHERE incident_id = %s", (iid,)).fetchone()[0]
            == "archived"
        )
        conn.execute("DELETE FROM incidents WHERE incident_id = %s", (iid,))


def test_a_queued_analysis_never_reopens_an_archived_incident():
    from cognicity import db

    with db.pool(get_settings().database_url).connection() as conn:
        iid = _test_incident(conn)  # created archived
    assert incidents.start_run(iid) is None
    with db.pool(get_settings().database_url).connection() as conn:
        assert (
            conn.execute("SELECT status FROM incidents WHERE incident_id = %s", (iid,)).fetchone()[0]
            == "archived"
        )
        conn.execute("DELETE FROM incidents WHERE incident_id = %s", (iid,))


def test_alerts_query_runs_and_leaves_archived_incidents_out():
    rows = incidents.recent_alerts(20)
    assert isinstance(rows, list)
    assert all(r["incident_status"] != "archived" for r in rows)


def test_a_job_whose_worker_died_is_claimed_again_after_its_lease():
    """A claimed job is a lease: a worker killed mid-analysis (pod moved, container restarted)
    must not leave the incident 'analysing' for ever."""
    from cognicity import db

    s = get_settings()
    with db.pool(s.database_url).connection() as conn:
        # the tests share the console's database (they need its ingested knowledge base): never touch live jobs
        if conn.execute("SELECT count(*) FROM jobs WHERE status IN ('queued', 'running')").fetchone()[0]:
            pytest.skip("live jobs in the queue")
        iid = _test_incident(conn)
        job = conn.execute(
            """INSERT INTO jobs (incident_id, kind, status, claimed_by, claimed_at, attempts)
               VALUES (%s, 'resume', 'running', 'dead-worker', now(), 1) RETURNING job_id""",
            (iid,),
        ).fetchone()[0]
    assert incidents.claim_job() is None  # the lease is still held
    with db.pool(s.database_url).connection() as conn:
        conn.execute(
            "UPDATE jobs SET claimed_at = now() - make_interval(secs => %s) WHERE job_id = %s",
            (s.job_lease_s + 5, job),
        )
    got = incidents.claim_job()
    assert got and got["job_id"] == job and got["attempts"] == 2
    # a graceful stop hands it back at once
    assert incidents.release_jobs() == 1
    got = incidents.claim_job()
    assert got and got["job_id"] == job and got["attempts"] == 3
    assert incidents.release_jobs() == 1
    assert incidents.claim_job() is None  # attempts used up: no endless retry of a job that kills workers
    with db.pool(s.database_url).connection() as conn:
        conn.execute("DELETE FROM incidents WHERE incident_id = %s", (iid,))


def test_prior_recipients_counts_sent_messages_of_earlier_runs_only():
    from cognicity import db

    with db.pool(get_settings().database_url).connection() as conn:
        iid = _test_incident(conn)
    sent = "2026-12-16T09:00:00Z"
    for run, node, recipient, sent_at in [
        (1, "dispatch", "red_crescent", sent),
        (1, "coordination", "coc_duty_officer", sent),
        (1, "coordination", "traffic_management", None),  # a draft that was never approved
        (2, "dispatch", "civil_defense", sent),  # this run, not an earlier one
        (2, "release", "red_crescent", sent),
    ]:
        incidents.trace(iid, run, node, "message", {"recipient": recipient, "sent_at": sent_at})
    try:
        assert incidents.prior_recipients(iid, 2) == {"red_crescent": 1, "coc_duty_officer": 1}
        assert incidents.prior_recipients(iid, 3)["red_crescent"] == 1
    finally:
        with db.pool(get_settings().database_url).connection() as conn:
            conn.execute("DELETE FROM trace WHERE incident_id = %s", (iid,))
            conn.execute("DELETE FROM incidents WHERE incident_id = %s", (iid,))


def test_the_readiness_check_names_what_is_missing():
    from cognicity import migrate

    assert migrate.missing(get_settings().database_url) is None
    assert migrate.missing("postgresql://nobody:x@127.0.0.1:1/none").startswith("OperationalError")


def test_the_pool_replaces_a_connection_the_database_dropped():
    """A database restart kills every pooled connection; the next caller must still get a working one."""
    url = get_settings().database_url
    with db.new_pool(url, max_size=1) as pool:
        with pool.connection() as conn:
            dropped = conn.info.backend_pid
        with psycopg.connect(url, autocommit=True) as admin:
            admin.execute("SELECT pg_terminate_backend(%s)", (dropped,))
        with pool.connection() as conn:
            assert conn.execute("SELECT 1").fetchone() == (1,)
            assert conn.info.backend_pid != dropped


def test_a_connection_to_an_address_that_never_answers_gives_up_in_seconds():
    """192.0.2.1 is reserved for documentation and never answers, like a pod that is gone."""
    started = time.monotonic()
    with pytest.raises(psycopg.OperationalError):
        psycopg.connect("postgresql://cognicity@192.0.2.1:5432/cognicity", **db.CONNECTION_OPTIONS)
    assert time.monotonic() - started < 15
