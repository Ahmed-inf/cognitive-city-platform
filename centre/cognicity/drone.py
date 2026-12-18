"""Drone verification flights, centre side (KB-03).

The operator presses "Request drone" on an incident: that press is the flight confirmation
KB-03 10.4 requires, and it is recorded with the operator's name. The agents may recommend a
flight (plan action `drone_verification`) but cannot launch one (KB-03 10.5): nothing here is
called from the workflow.

The command goes to the drone bridge on the edge box over MQTT. The bridge reports its state
on a retained status topic; the worker passes those messages to `on_status`, which keeps the
flight record (KB-03 15.1). What the drone sees comes back as an ordinary `drone_verification`
event and joins the incident like any other source.
"""

import logging
from uuid import uuid4

from psycopg.errors import UniqueViolation
from psycopg.types.json import Jsonb

from cognicity import bus, db, geo, incidents
from cognicity.config import get_settings
from contracts import FINAL_DRONE_STATES, DroneCommand, DroneStatus, drone_command_topic

log = logging.getLogger("centre.drone")

MISSION_COLS = (
    "mission_id, drone_id, incident_id, lat, lon, location_name, requested_by, requested_at, state, mode, "
    "took_off_at, landed_at, verdict_event_id, abort_reason, status, updated_at"
)
FINAL = tuple(FINAL_DRONE_STATES)
# The bridge reports at least every 10 s. Shared MQTT subscriptions do not deliver retained
# messages, so silence, not only the last will, is what marks a bridge offline.
LIVE_STATE = "CASE WHEN updated_at < now() - interval '30 seconds' THEN 'offline' ELSE state END"


class DroneError(RuntimeError):
    def __init__(self, message: str, status: int = 409):
        super().__init__(message)
        self.status = status


def default_drone() -> str:
    return geo.city().get("drone", {}).get("id", "drone-tello-01")


def _row(cols: str, r) -> dict:
    return dict(zip([c.strip() for c in cols.split(",")], r, strict=True))


def _close_stale(conn) -> None:
    """Missions the bridge never answered, or stopped reporting on, are closed as failed so they
    do not block the next flight. The bridge itself lands the drone on its own timers."""
    s = get_settings()
    conn.execute(
        f"""UPDATE drone_missions SET state = 'failed', updated_at = now(),
                   abort_reason = CASE WHEN state = 'requested' THEN 'drone bridge did not answer'
                                       ELSE 'no status from the drone bridge' END
            WHERE state NOT IN {FINAL!r}
              AND ((state = 'requested' AND requested_at < now() - make_interval(secs => %s))
                   OR updated_at < now() - make_interval(secs => %s))""",
        (s.drone_request_timeout_s, s.drone_stale_s),
    )


def request_mission(incident_id: str, operator: str, drone_id: str | None = None) -> dict:
    s = get_settings()
    drone_id = drone_id or default_drone()
    operator = operator.strip()
    if not operator:
        raise DroneError("the operator's name is required to confirm a flight (KB-03 10.4)", 422)
    with db.pool(s.database_url).connection() as conn:
        try:
            inc = incidents.load(conn, incident_id)
        except KeyError as e:
            raise DroneError(f"unknown incident {incident_id}", 404) from e
        if inc["status"] in ("closed", "archived", "rejected"):
            raise DroneError(f"{incident_id} is {inc['status']}")
        drone = conn.execute(f"SELECT {LIVE_STATE} FROM drones WHERE drone_id = %s", (drone_id,)).fetchone()
        if not drone or drone[0] == "offline":
            raise DroneError(f"{drone_id} is offline: start the drone bridge on the edge box", 503)
        mission_id = f"M-{uuid4().hex[:8]}"
        with conn.transaction():
            _close_stale(conn)
            try:
                conn.execute(
                    """INSERT INTO drone_missions (mission_id, drone_id, incident_id, lat, lon, location_name,
                                                   requested_by)
                       VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                    (
                        mission_id,
                        drone_id,
                        incident_id,
                        inc["lat"],
                        inc["lon"],
                        inc.get("location_name"),
                        operator,
                    ),
                )
            except UniqueViolation as e:
                raise DroneError(f"{drone_id} is already on a flight") from e
    cmd = DroneCommand(
        cmd="verify",
        mission_id=mission_id,
        incident_id=incident_id,
        lat=inc["lat"],
        lon=inc["lon"],
        location_id=inc.get("location_id"),
        location_name=inc.get("location_name"),
        requested_by=operator,
    )
    try:
        bus.publish(drone_command_topic(drone_id), cmd.model_dump_json())
    except bus.BusError as e:
        _set(mission_id, state="failed", abort_reason=str(e))
        raise DroneError(str(e), 503) from e
    log.info("%s: %s confirmed by %s for %s", mission_id, drone_id, operator, incident_id)
    return get_mission(mission_id)


def launch_on_approval(incident_id: str, approval: dict, decision: dict) -> dict | None:
    """KB-03 §10.4: the operator confirms a flight with one action. Approving the plan's drone
    verification is that action, so it launches the flight; the agents never do (KB-03 §10.5).
    Every path that records a decision (console, API, scenario replay) calls this, so "approved"
    always means "flying". Returns the mission, {"error": ...} if the drone cannot fly, or None
    when no flight was approved."""
    offered = {a["index"] for a in approval.get("actions", []) if a.get("kind") == "drone_verification"}
    chosen = offered if decision.get("actions") is None else offered & set(decision["actions"])
    if decision.get("decision") not in ("approve", "edit") or not chosen:
        return None
    try:
        return request_mission(incident_id, decision.get("officer") or "")
    except DroneError as e:
        return {"error": str(e)}


def record_decision(inc: dict, decision: dict) -> tuple[int | None, dict | None]:
    """Record the duty officer's decision once. If it approves the drone verification, the flight
    is launched first and its result is recorded with the decision, so the report says whether the
    drone flew (busy, offline) instead of "sent". Returns (run, flight); run is None when the
    incident was not waiting, and then nothing flies."""
    iid = inc["incident_id"]
    if inc.get("status") != "awaiting_approval":
        return None, None
    flight = launch_on_approval(iid, inc.get("approval") or {}, decision)
    launched = bool(flight and flight.get("mission_id"))
    note = {"mission_id": flight["mission_id"]} if launched else flight  # the decision is stored as JSON
    try:
        run = incidents.decide(iid, {**decision, "flight": note})
    except Exception:
        if launched:
            land(decision.get("officer") or "system")
        raise
    if run is None and launched:
        land(decision.get("officer") or "system")  # the decision did not count, so neither does the flight
        flight = None
    return run, flight


def land(operator: str, drone_id: str | None = None) -> dict:
    """Land now. Goes straight to the bridge, which puts it ahead of everything else."""
    drone_id = drone_id or default_drone()
    cmd = DroneCommand(cmd="land", requested_by=operator or "operator")
    try:
        bus.publish(drone_command_topic(drone_id), cmd.model_dump_json())
    except bus.BusError as e:
        raise DroneError(str(e), 503) from e
    log.warning("LAND NOW sent to %s by %s", drone_id, operator)
    return {"drone_id": drone_id, "sent": True}


def on_status(st: DroneStatus) -> None:
    """Called by the worker for every status message (retained ones are re-delivered on restart,
    so this must be idempotent)."""
    s = get_settings()
    status = Jsonb(st.model_dump(mode="json"))
    with db.pool(s.database_url).connection() as conn, conn.transaction():
        conn.execute(
            """INSERT INTO drones (drone_id, state, status, updated_at) VALUES (%s, %s, %s, now())
               ON CONFLICT (drone_id) DO UPDATE SET state = EXCLUDED.state, status = EXCLUDED.status,
                                                    updated_at = now()""",
            (st.drone_id, st.state, status),
        )
        if st.state == "offline":
            conn.execute(
                f"""UPDATE drone_missions SET state = 'failed', abort_reason = 'drone bridge went offline',
                           updated_at = now()
                    WHERE drone_id = %s AND state NOT IN {FINAL!r}""",
                (st.drone_id,),
            )
            return
        if not st.mission_id:
            return
        conn.execute(
            f"""UPDATE drone_missions SET
                   state = %(state)s,
                   mode = %(mode)s,
                   status = %(status)s,
                   took_off_at = CASE WHEN took_off_at IS NULL AND %(state)s IN ('taking_off', 'en_route', 'on_scene')
                                      THEN %(at)s ELSE took_off_at END,
                   landed_at = CASE WHEN %(state)s IN ('landed', 'aborted') AND took_off_at IS NOT NULL
                                    THEN coalesce(landed_at, %(at)s) ELSE landed_at END,
                   abort_reason = CASE WHEN %(state)s IN ('aborted', 'failed') THEN %(message)s
                                       ELSE abort_reason END,
                   verdict_event_id = coalesce(%(verdict)s, verdict_event_id),
                   updated_at = now()
                WHERE mission_id = %(mission)s AND state NOT IN {FINAL!r}""",
            {
                "state": st.state,
                "mode": st.mode,
                "status": status,
                "at": st.at,
                "message": st.message,
                "verdict": st.verdict_event_id,
                "mission": st.mission_id,
            },
        )


def _set(mission_id: str, **fields) -> None:
    s = get_settings()
    sets = ", ".join(f"{k} = %({k})s" for k in fields)
    with db.pool(s.database_url).connection() as conn:
        conn.execute(
            f"UPDATE drone_missions SET {sets}, updated_at = now() WHERE mission_id = %(mission_id)s",
            {**fields, "mission_id": mission_id},
        )


def get_mission(mission_id: str) -> dict:
    s = get_settings()
    with db.pool(s.database_url).connection() as conn:
        r = conn.execute(
            f"SELECT {MISSION_COLS} FROM drone_missions WHERE mission_id = %s", (mission_id,)
        ).fetchone()
    if not r:
        raise DroneError(f"unknown mission {mission_id}", 404)
    return _row(MISSION_COLS, r)


def overview(limit: int = 20) -> dict:
    """Drones with their last status, and recent flights."""
    s = get_settings()
    with db.pool(s.database_url).connection() as conn:
        with conn.transaction():
            _close_stale(conn)
        drones = conn.execute(
            f"SELECT drone_id, {LIVE_STATE}, status, updated_at FROM drones ORDER BY drone_id"
        ).fetchall()
        missions = conn.execute(
            f"SELECT {MISSION_COLS} FROM drone_missions ORDER BY requested_at DESC LIMIT %s", (limit,)
        ).fetchall()
    known = {d[0] for d in drones}
    out = [{"drone_id": d[0], "state": d[1], "status": d[2], "updated_at": d[3]} for d in drones]
    if default_drone() not in known:
        out.append({"drone_id": default_drone(), "state": "offline", "status": {}, "updated_at": None})
    return {"drones": out, "missions": [_row(MISSION_COLS, m) for m in missions]}
