"""Database setup, run once per release (Kubernetes Job, compose one-shot).

python -m cognicity.migrate              apply the migrations and the graph's checkpoint tables
python -m cognicity.migrate --wait       wait until that is done (an init container of each service)
python -m cognicity.migrate --wait --kb  ... and the knowledge base is loaded (the agent runner needs it)
"""

import argparse
import logging
import sys
import time

import psycopg
from langgraph.checkpoint.postgres import PostgresSaver

from cognicity import db
from cognicity.config import get_settings

log = logging.getLogger("centre.migrate")


def missing(url: str, kb: bool = False) -> str | None:
    """What is not ready yet, or None when the database is ready for the services."""
    try:
        with psycopg.connect(url, connect_timeout=5) as conn:
            done = {r[0] for r in conn.execute("SELECT name FROM schema_migrations")}
            pending = [s.name for s in db.migration_scripts() if s.name not in done]
            if pending:
                return f"migrations pending: {', '.join(pending)}"
            if conn.execute("SELECT to_regclass('checkpoints')").fetchone()[0] is None:
                return "graph checkpoint tables missing"
            if kb and not conn.execute("SELECT EXISTS (SELECT 1 FROM kb_chunks)").fetchone()[0]:
                return "knowledge base not loaded"
    except psycopg.Error as e:
        return f"{type(e).__name__}: {str(e).strip().splitlines()[0] if str(e).strip() else 'no detail'}"
    return None


def wait(url: str, kb: bool, timeout_s: float) -> bool:
    deadline, last = time.monotonic() + timeout_s, None
    while (why := missing(url, kb)) is not None:
        if why != last:
            log.info("waiting: %s", why)
            last = why
        if time.monotonic() > deadline:
            log.error("database not ready after %.0f s: %s", timeout_s, why)
            return False
        time.sleep(3)
    log.info("database ready%s", " with the knowledge base" if kb else "")
    return True


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--wait", action="store_true", help="wait for another process to set the database up")
    ap.add_argument("--kb", action="store_true", help="with --wait: also wait for the knowledge base")
    ap.add_argument("--timeout", type=float, default=900.0, help="seconds to wait before failing")
    args = ap.parse_args()
    logging.basicConfig(level="INFO", format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    url = get_settings().database_url
    if args.wait:
        sys.exit(0 if wait(url, args.kb, args.timeout) else 1)
    applied = db.migrate(url)
    print(f"migrations applied: {', '.join(applied) or 'none (up to date)'}")
    # LangGraph's checkpoint tables have their own versioned migrations
    with PostgresSaver.from_conn_string(url) as saver:
        saver.setup()
    print("graph checkpoint tables ready")


if __name__ == "__main__":
    main()
