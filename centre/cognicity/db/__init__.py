"""Postgres access: one connection pool, plain SQL, ordered migration files."""

import atexit
import logging
import threading
from importlib.resources import files

from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from contracts import CityEvent, is_trigger

log = logging.getLogger("centre.db")

_pool: ConnectionPool | None = None
_lock = threading.Lock()


def pool(url: str) -> ConnectionPool:
    """One pool per process. The lock matters: runner threads start together, and without it
    each would build its own pool and the losers would be garbage-collected mid-flight."""
    global _pool
    with _lock:
        if _pool is None:
            _pool = new_pool(url)
            atexit.register(close)
    return _pool


# For every connection the centre opens. Without a connect timeout, an attempt made while the
# database's address still points at a pod that is gone waits for minutes (TCP keeps resending to
# the old address), and a pool waiting on it opens nothing else. Keepalives find a connection whose
# server vanished without closing it (a node lost), which would otherwise look idle for ever.
CONNECTION_OPTIONS = {
    "connect_timeout": 5,
    "keepalives": 1,
    "keepalives_idle": 30,
    "keepalives_interval": 10,
    "keepalives_count": 3,
}


def new_pool(url: str, max_size: int = 10, **kwargs) -> ConnectionPool:
    """`check` tests a connection before handing it out: after the database restarts, every idle
    connection in the pool is dead, and without the check the first callers would get them."""
    return ConnectionPool(
        url,
        min_size=1,
        max_size=max_size,
        open=True,
        kwargs={"autocommit": True, **CONNECTION_OPTIONS, **kwargs},
        check=ConnectionPool.check_connection,
    )


def close() -> None:
    global _pool
    with _lock:
        if _pool is not None:
            _pool.close()
            _pool = None


MIGRATION_LOCK = 7_301_001  # pg_advisory_lock key for schema migrations (any constant)


def migrate(url: str) -> list[str]:
    """Apply migrations/NNN_*.sql in order, once each. Run as a Kubernetes Job before rollout.

    One migrator at a time: the migrate Job and a starting worker may run together."""
    with pool(url).connection() as conn:
        conn.execute("SELECT pg_advisory_lock(%s)", (MIGRATION_LOCK,))
        try:
            return _apply_migrations(conn)
        finally:
            conn.execute("SELECT pg_advisory_unlock(%s)", (MIGRATION_LOCK,))


def migration_scripts() -> list:
    return sorted(
        p for p in files("cognicity.db").joinpath("migrations").iterdir() if p.name.endswith(".sql")
    )


def _apply_migrations(conn) -> list[str]:
    conn.execute(
        "CREATE TABLE IF NOT EXISTS schema_migrations (name TEXT PRIMARY KEY, at TIMESTAMPTZ DEFAULT now())"
    )
    done = {r[0] for r in conn.execute("SELECT name FROM schema_migrations").fetchall()}
    scripts = migration_scripts()
    applied = []
    for script in scripts:
        if script.name in done:
            continue
        with conn.transaction():
            conn.execute(script.read_text(encoding="utf-8"))
            conn.execute("INSERT INTO schema_migrations (name) VALUES (%s)", (script.name,))
        applied.append(script.name)
        log.info("applied migration %s", script.name)
    return applied


def insert_event(url: str, ev: CityEvent) -> bool:
    """Idempotent: a re-delivered MQTT message (QoS 1) is stored once."""
    with pool(url).connection() as conn:
        return insert_event_on(conn, ev)


def insert_event_on(conn, ev: CityEvent) -> bool:
    """Same, on the caller's connection, so it can share a transaction."""
    cur = conn.execute(
        """INSERT INTO events (event_id, source_type, source_id, event_type, ts, lat, lon, location_id,
                               confidence, is_trigger, body)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
           ON CONFLICT (event_id) DO NOTHING""",
        (
            ev.event_id,
            ev.source_type,
            ev.source_id,
            ev.event_type.value,
            ev.timestamp,
            ev.location.lat,
            ev.location.lon,
            ev.location_id,
            ev.confidence,
            is_trigger(ev.event_type),
            Jsonb(ev.model_dump(mode="json")),
        ),
    )
    return cur.rowcount == 1


def recent_events(url: str, limit: int = 50, triggers_only: bool = False) -> list[dict]:
    with pool(url).connection() as conn:
        rows = conn.execute(
            f"SELECT body FROM events {'WHERE is_trigger' if triggers_only else ''} ORDER BY ts DESC LIMIT %s",
            (limit,),
        ).fetchall()
    return [r[0] for r in rows]


def ping(url: str) -> bool:
    with pool(url).connection() as conn:
        return conn.execute("SELECT 1").fetchone()[0] == 1
