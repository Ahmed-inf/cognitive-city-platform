"""Live updates for the dashboard: Postgres NOTIFY -> this API replica -> its browsers.

Database triggers (migration 005) send a small JSON message on channel 'city' for every
committed change to events, incidents, the audit trace, drone flights and video jobs. Each
API replica holds one LISTEN connection and forwards messages to the WebSockets it serves.
No writer knows about the dashboard, and adding API replicas needs no message broker.

The browser treats a message as "this changed": it updates what it can from the message and
refetches the rest, so a message lost during a reconnect costs nothing (it refetches on
reconnect too).
"""

import asyncio
import contextlib
import json
import logging

import psycopg

from cognicity import db

log = logging.getLogger("centre.live")


class Hub:
    def __init__(self, database_url: str):
        self.url = database_url
        self.clients: set[asyncio.Queue] = set()
        self._task: asyncio.Task | None = None

    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=500)
        self.clients.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue) -> None:
        self.clients.discard(q)

    def publish(self, msg: dict) -> None:
        for q in list(self.clients):
            try:
                q.put_nowait(msg)
            except asyncio.QueueFull:
                # a stalled browser: drop its backlog and tell it to refetch everything
                while not q.empty():
                    q.get_nowait()
                q.put_nowait({"kind": "resync"})

    async def _listen(self) -> None:
        delay = 1.0
        while True:
            try:
                async with await psycopg.AsyncConnection.connect(
                    self.url, autocommit=True, **db.CONNECTION_OPTIONS
                ) as conn:
                    await conn.execute("LISTEN city")
                    log.info("listening for live updates")
                    delay = 1.0
                    self.publish({"kind": "resync"})  # anything missed while disconnected
                    async for n in conn.notifies():
                        try:
                            self.publish(json.loads(n.payload))
                        except json.JSONDecodeError:
                            log.warning("bad notify payload: %.200s", n.payload)
            except asyncio.CancelledError:
                raise
            except Exception as e:  # noqa: BLE001 - database restarts are expected; keep retrying
                log.warning("live updates: %s; retrying in %.0f s", e.__class__.__name__, delay)
                await asyncio.sleep(delay)
                delay = min(delay * 2, 15.0)

    def start(self) -> None:
        self._task = asyncio.create_task(self._listen(), name="live-listen")

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
