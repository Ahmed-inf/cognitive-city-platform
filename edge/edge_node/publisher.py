"""Sends CityEvents to the centre over MQTT, store-and-forward with end-to-end acks.

Every event is first written to a durable outbox on disk (see outbox.py). A background
thread sends the outbox in order, one event at a time, and moves the cursor only when
the *centre* confirms it stored the event (a message on `city/acks/<source_id>`).

Why not trust the broker's QoS 1 PUBACK: it only means the broker has the message.
Measured with Mosquitto 2.1: after a broker restart, shared subscriptions are not
restored, and events arriving before the workers resubscribe are dropped although the
publisher got its PUBACK. So the edge waits for the centre and resends after
`ack_timeout_s`; the centre stores each event_id once, so a resend is harmless.

- broker or centre down: events wait in the outbox and go out when it is back;
- edge crash: unconfirmed events are sent by the next run for the same camera.

A per-run `events.jsonl` is also kept as evidence of what this run produced.
"""

import json
import logging
import threading
from pathlib import Path
from urllib.parse import urlparse

import paho.mqtt.client as mqtt
from pydantic import ValidationError

from contracts import CityEvent, ack_topic, topic_for
from edge_node.outbox import Outbox

log = logging.getLogger("edge.publisher")


class Publisher:
    def __init__(
        self,
        mqtt_url: str | None,
        log_path: Path,
        source_id: str,
        outbox_dir: Path | None = None,
        ack_timeout_s: float = 10.0,
    ):
        self.log_path = log_path
        log_path.parent.mkdir(parents=True, exist_ok=True)
        self.client: mqtt.Client | None = None
        self.outbox: Outbox | None = None
        if not mqtt_url:
            return

        self.outbox = Outbox(outbox_dir or log_path.parent)
        self.ack_topic = ack_topic(source_id)
        self.ack_timeout_s = ack_timeout_s
        self._ready = threading.Event()  # connected and subscribed to our ack topic
        self._wake = threading.Event()
        self._closing = threading.Event()
        self._stop = threading.Event()
        self._confirmed: set[str] = set()
        self._cv = threading.Condition()

        u = urlparse(mqtt_url)
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"edge-{log_path.parent.name}")
        if u.username:
            self.client.username_pw_set(u.username, u.password)
        if u.scheme == "mqtts":
            self.client.tls_set()
        self.client.on_connect = self._on_connect
        self.client.on_subscribe = self._on_subscribe
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_ack
        self.client.reconnect_delay_set(min_delay=1, max_delay=10)
        # connect_async + loop_start: paho keeps retrying in the background, including the first connect
        self.client.connect_async(u.hostname or "localhost", u.port or 1883, keepalive=30)
        self.client.loop_start()

        if backlog := self.outbox.pending():
            log.info("%d event(s) from earlier runs waiting in the outbox", backlog)
        self._thread = threading.Thread(target=self._forward, name="edge-forwarder", daemon=True)
        self._thread.start()

    def publish(self, event: CityEvent) -> None:
        data = event.model_dump_json()
        with self.log_path.open("a", encoding="utf-8") as f:
            f.write(data + "\n")
        if self.outbox is not None:
            self.outbox.append(data)
            self._wake.set()

    def close(self, drain_s: float = 10.0) -> None:
        """Give the forwarder up to `drain_s` to empty the outbox, then stop."""
        if self.client is None or self.outbox is None:
            return
        self._closing.set()
        self._wake.set()
        self._thread.join(drain_s)
        if left := self.outbox.pending():
            log.warning(
                "%d event(s) not confirmed by the centre yet; the next run for this camera sends them", left
            )
        self._stop.set()
        with self._cv:
            self._cv.notify_all()
        self._thread.join(2)
        self.client.loop_stop()
        self.client.disconnect()

    # --- paho callbacks (run on paho's network thread)

    def _on_connect(self, client, _userdata, _flags, reason, _props):
        if reason.is_failure:
            log.warning("MQTT connect refused: %s", reason)
            return
        log.info("MQTT connected")
        client.subscribe(self.ack_topic, qos=1)

    def _on_subscribe(self, _client, _userdata, _mid, _reasons, _props):
        self._ready.set()

    def _on_disconnect(self, _client, _userdata, _flags, reason, _props):
        if self._ready.is_set():
            log.warning("MQTT disconnected (%s); events wait in the outbox", reason)
        self._ready.clear()

    def _on_ack(self, _client, _userdata, msg):
        try:
            event_id = json.loads(msg.payload)["event_id"]
        except (ValueError, KeyError, TypeError):
            return
        with self._cv:
            self._confirmed.add(event_id)
            self._cv.notify_all()

    # --- forwarder thread

    def _forward(self) -> None:
        assert self.client is not None and self.outbox is not None
        while not self._stop.is_set():
            item = self.outbox.peek()
            if item is None:
                if self._closing.is_set():
                    return
                self._wake.wait(0.5)
                self._wake.clear()
                continue
            line, end = item
            try:
                event = CityEvent.model_validate_json(line)
            except ValidationError:
                log.error("skipping a malformed outbox line")
                self.outbox.ack(end)
                continue
            if not self._ready.wait(0.5):
                continue
            # One event in flight at a time keeps the order and the cursor simple.
            eid = event.event_id
            self.client.publish(topic_for(event), line, qos=1)
            with self._cv:
                self._cv.wait_for(
                    lambda eid=eid: eid in self._confirmed or self._stop.is_set(), self.ack_timeout_s
                )
                confirmed = eid in self._confirmed
                self._confirmed.discard(eid)
            if confirmed:
                self.outbox.ack(end)
            elif not self._stop.is_set():
                log.warning("no confirmation for %s after %.0f s; resending", eid, self.ack_timeout_s)
