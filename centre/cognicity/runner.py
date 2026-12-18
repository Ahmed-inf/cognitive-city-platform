"""The agent runner: claims jobs from Postgres and drives the incident graph.

    python -m cognicity.runner

Scales like the ingest workers: run any number of replicas. A job is claimed with
FOR UPDATE SKIP LOCKED and an incident is never analysed by two runners at once.
Graph state is checkpointed in Postgres (thread = "<incident>:<run>"), so a paused
approval survives restarts and can be resumed by any replica.

Jobs:
  run     new evidence: start run N+1 (earlier runs are superseded)
  resume  a duty-officer decision or timeout: resume run N at the approval step
"""

import logging
import signal
import threading
import time
from datetime import UTC, datetime
from pathlib import Path

from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.types import Command
from psycopg.rows import dict_row

from cognicity import db, geo, health, incidents, rag
from cognicity.agents.graph import Deps, build_graph
from cognicity.agents.tools import DECLARATIONS, InvestigationTools
from cognicity.config import get_settings
from cognicity.llm import get_llm, quiet_http_logs

log = logging.getLogger("centre.runner")


def default_deps() -> Deps:
    s = get_settings()

    def retrieve(queries: list[str]) -> tuple[list[dict], bool]:
        passages, degraded = rag.search_each(queries, k_each=3)
        return [p.model_dump() for p in passages], degraded

    return Deps(
        llm=get_llm(),
        trace=incidents.trace,
        update_incident=incidents.update,
        retrieve=retrieve,
        get_chunks=lambda ids: [p.model_dump() for p in rag.get_chunks(ids)],
        tools_for=InvestigationTools,
        declarations=DECLARATIONS,
        prior_observations=incidents.prior_observations,
        prior_dispatches=incidents.prior_dispatches,
        prior_approvals=incidents.prior_approvals,
        prior_recipients=incidents.prior_recipients,
        run_stats=incidents.run_stats,
        media_root=Path(s.media_root),
        approval_timeout_s=s.approval_timeout_s,
    )


def checkpointer() -> PostgresSaver:
    s = get_settings()
    pool = db.new_pool(
        s.database_url, max_size=s.worker_threads + 1, prepare_threshold=0, row_factory=dict_row
    )
    saver = PostgresSaver(pool)
    saver.setup()  # idempotent: creates or migrates the checkpoint tables
    return saver


def city_context(inc: dict) -> dict:
    return {
        "diversions": geo.diversions(inc["location_id"]),
        "facilities": [
            f
            for kind in ("hospital", "ems_station", "civil_defense", "traffic_police")
            for f in geo.nearest_facilities(inc["lat"], inc["lon"], kind, n=1)
        ],
        "weather": geo.weather(),
        "location_name_ar": (geo.location(inc["location_id"]) or {}).get("name_ar"),
    }


def _jsonable(d: dict) -> dict:
    return {k: (v.isoformat() if isinstance(v, datetime) else v) for k, v in d.items()}


class Runner:
    def __init__(self, deps: Deps | None = None, saver=None):
        self.graph = build_graph(deps or default_deps(), saver or checkpointer())
        self.stop = threading.Event()

    def handle(self, job: dict) -> None:
        iid = job["incident_id"]
        if job["kind"] == "run":
            started = incidents.start_run(iid)
            if started is None:
                log.info("%s: not open any more; analysis skipped", iid)
                return
            run, inc, events = started
            config = {"configurable": {"thread_id": f"{iid}:{run}"}}
            log.info("%s run %d: %d events", iid, run, len(events))
            state = {
                "incident_id": iid,
                "run": run,
                "incident": _jsonable(inc),
                "events": events,
                "city": city_context(inc),
                "degraded": [],
                "messages": [],
            }
            out = self.graph.invoke(state, config, durability="sync")
        else:
            run = job["payload"]["run"]
            config = {"configurable": {"thread_id": f"{iid}:{run}"}}
            snap = self.graph.get_state(config)
            if "await_approval" in (snap.next or ()):
                log.info("%s run %d: resuming with %s", iid, run, job["payload"]["decision"]["decision"])
                out = self.graph.invoke(Command(resume=job["payload"]["decision"]), config, durability="sync")
            elif snap.next and job.get("attempts", 1) > 1:
                # the decision was taken in, then the worker stopped mid-way: carry on from the last
                # checkpoint (the steps already done are not repeated, so no message goes out twice)
                log.info("%s run %d: continuing after an interruption at %s", iid, run, ", ".join(snap.next))
                out = self.graph.invoke(None, config, durability="sync")
            else:
                log.info(
                    "%s run %d: nothing waiting for a decision (superseded or already decided)", iid, run
                )
                return
        if "__interrupt__" in out:
            log.info("%s run %d: waiting for the duty officer", iid, run)
        else:
            r = out["report"]
            log.info(
                "%s run %d: %s, %s, confidence %d%%%s",
                iid,
                run,
                r["incident_label"],
                r["severity"],
                r["confidence"]["percent"],
                " (manual review)" if r["manual_review"] else "",
            )

    def work(self) -> None:
        while not self.stop.is_set():
            try:
                job = incidents.claim_job()
            except Exception:  # database unreachable: keep the thread, try again
                log.exception("could not claim a job; retrying in 5 s")
                self.stop.wait(5)
                continue
            if job is None:
                self.stop.wait(0.5)
                continue
            try:
                self.handle(job)
                incidents.finish_job(job["job_id"])
            except Exception as e:  # one bad incident must not stop the runner
                log.exception("job %s for %s failed", job["job_id"], job["incident_id"])
                try:
                    incidents.finish_job(job["job_id"], f"{type(e).__name__}: {e}")
                    incidents.trace(
                        job["incident_id"],
                        0,
                        "system",
                        "error",
                        {"job": job["job_id"], "error": str(e)[:500]},
                    )
                except Exception:  # the database is down too: the job's lease expires and it is retried
                    log.exception("could not record the failure of job %s", job["job_id"])

    def sweep_timeouts(self) -> None:
        """KB-02 §5.3: no decision within the timeout -> resume with 'timeout'."""
        s = get_settings()
        while not self.stop.wait(5):
            try:
                self._time_out_approvals(s.approval_timeout_s)
            except Exception:  # database unreachable: keep the thread, try again next round
                log.exception("approval timeout sweep failed; retrying")

    def _time_out_approvals(self, timeout_s: float) -> None:
        for iid in incidents.approval_timeouts(timeout_s):
            run = incidents.decide(
                iid,
                {
                    "decision": "timeout",
                    "officer": "system",
                    "note": f"no decision within {timeout_s:.0f} s (KB-02 §5.3)",
                },
            )
            if run is not None:
                log.warning("%s run %d: approval timed out", iid, run)


def main() -> None:
    s = get_settings()
    logging.basicConfig(level=s.log_level, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    quiet_http_logs()
    runner = Runner()
    threads = [
        threading.Thread(target=runner.work, name=f"runner-{i}", daemon=True) for i in range(s.worker_threads)
    ]
    threads.append(threading.Thread(target=runner.sweep_timeouts, name="timeouts", daemon=True))
    for t in threads:
        t.start()
    signal.signal(signal.SIGTERM, lambda *_: runner.stop.set())
    log.info(
        "runner up: %d threads, started %s", s.worker_threads, datetime.now(UTC).isoformat(timespec="seconds")
    )
    try:
        while not runner.stop.is_set():
            if all(t.is_alive() for t in threads):  # liveness probe: cognicity.health
                health.beat("agents")
            time.sleep(1)
    except KeyboardInterrupt:
        runner.stop.set()
    deadline = time.monotonic() + s.shutdown_grace_s  # docker/k8s grace period is set a little longer
    for t in threads:
        t.join(timeout=max(0.0, deadline - time.monotonic()))  # let analyses in progress finish
    if n := incidents.release_jobs():
        log.warning("handed back %d unfinished job(s) for the next worker", n)


if __name__ == "__main__":
    main()
