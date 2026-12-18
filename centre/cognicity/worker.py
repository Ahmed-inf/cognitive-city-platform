"""Worker: MQTT in -> validate -> store -> confirm, then correlate into an incident.

Also records what the edge reports about its control work: drone status (flight records,
KB-03 15.1) and the progress of uploaded-video jobs. Database triggers turn every write into a
live update for the dashboard.

Runs as its own container so long agent runs never block API requests.

Delivery is end-to-end: after an event is stored, the worker publishes its event_id on
`city/acks/<source_id>`, and the edge keeps the event in its outbox until then (resending
after a timeout). The broker's own QoS 1 ack is not enough: measured with Mosquitto 2.1,
shared subscriptions are lost on a broker restart, and events queue for offline replicas.

Scaling: replicas join one MQTT shared subscription ($share/<group>/<topic>), so the broker
hands each event to one replica. Sessions are clean, so a replica that dies stops receiving
work at once; whatever it had not confirmed, the edge resends. The insert ignores an
event_id it already has, so resends are harmless.
"""

import json
import logging
import signal
import socket
import sys
import threading
from urllib.parse import urlparse

import paho.mqtt.client as mqtt
from pydantic import ValidationError

from cognicity import db, drone, health, incidents, uploads
from cognicity.config import get_settings
from contracts import CityEvent, DroneStatus, JobStatus, ack_topic

STATUS_TOPICS = ("city/drone/+/status", "city/edge/jobs/+/status")

log = logging.getLogger("centre.worker")


def main() -> None:
    s = get_settings()
    logging.basicConfig(level=s.log_level, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    db.migrate(s.database_url)

    def shared(t: str) -> str:
        return f"$share/{s.mqtt_share_group}/{t}" if s.mqtt_share_group else t

    topic = shared(s.mqtt_topic)
    client_id = f"centre-worker-{s.worker_id or socket.gethostname()}"
    stop = threading.Event()
    failed = threading.Event()

    def on_connect(client, _userdata, _flags, reason, _props):
        log.info("MQTT connected as %s (%s), subscribing %s", client_id, reason, topic)
        client.subscribe([(topic, 1)] + [(shared(t), 1) for t in STATUS_TOPICS])

    def on_status(client, msg) -> None:
        """Drone and job status: no end-to-end ack (the retained / latest message is the state)."""
        try:
            if msg.topic.startswith("city/drone/"):
                drone.on_status(DroneStatus.model_validate_json(msg.payload))
            else:
                uploads.on_status(JobStatus.model_validate_json(msg.payload))
        except ValidationError as e:
            log.warning("rejected status on %s: %s", msg.topic, e.errors()[:2])
        except Exception:
            log.exception("could not record status from %s", msg.topic)
        client.ack(msg.mid, msg.qos)

    def on_message(client, _userdata, msg):
        if not msg.topic.startswith("city/events/"):
            on_status(client, msg)
            return
        try:
            ev = CityEvent.model_validate_json(msg.payload)
        except ValidationError as e:
            log.warning("rejected message on %s: %s", msg.topic, e.errors()[:2])
            client.ack(msg.mid, msg.qos)  # a malformed message never becomes valid: do not redeliver
            return
        try:
            stored, _ = incidents.ingest_event(ev)
        except Exception:
            # No confirmation: the edge resends after its timeout. Exit so compose/Kubernetes
            # restart us with a fresh connection pool (crash-only).
            log.exception("database write failed for %s; exiting, the edge will resend it", ev.event_id)
            failed.set()
            stop.set()
            return
        client.ack(msg.mid, msg.qos)  # broker hop: acknowledge only after the event is stored
        # end to end: tell the source it can drop the event (also for a duplicate we already had)
        client.publish(ack_topic(ev.source_id), json.dumps({"event_id": ev.event_id}), qos=1)
        if stored:
            log.info(
                "stored %s %s from %s (conf %.2f)",
                ev.event_type.value,
                ev.event_id,
                ev.source_id,
                ev.confidence,
            )

    u = urlparse(s.mqtt_url)
    client = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2, client_id=client_id, protocol=mqtt.MQTTv5, manual_ack=True
    )
    if u.username:
        client.username_pw_set(u.username, u.password)
    if u.scheme == "mqtts":
        client.tls_set()
    client.on_connect, client.on_message = on_connect, on_message
    client.reconnect_delay_set(min_delay=1, max_delay=10)
    client.connect(u.hostname or "localhost", u.port or 1883, keepalive=30, clean_start=True)

    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    client.loop_start()
    # liveness: connected to the broker within the last two minutes (Kubernetes probe, cognicity.health)
    while not stop.wait(10):
        if client.is_connected():
            health.beat("worker")
    client.loop_stop()
    client.disconnect()
    if failed.is_set():
        sys.exit(1)


if __name__ == "__main__":
    main()
