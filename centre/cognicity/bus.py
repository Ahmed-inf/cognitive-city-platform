"""Messages from the API to the edge: drone commands and video jobs.

One MQTT client per API process, connected on first use. QoS 1, and the call waits for the
broker's PUBACK, so the operator sees an error instead of a button that silently did nothing.
"""

import logging
import os
import socket
import threading
from urllib.parse import urlparse

import paho.mqtt.client as mqtt

from cognicity.config import get_settings

log = logging.getLogger("centre.bus")
_client: mqtt.Client | None = None
_lock = threading.Lock()


class BusError(RuntimeError):
    pass


def _get() -> mqtt.Client:
    global _client
    with _lock:
        if _client is None:
            u = urlparse(get_settings().mqtt_url)
            c = mqtt.Client(
                mqtt.CallbackAPIVersion.VERSION2,
                client_id=f"centre-api-{socket.gethostname()}-{os.getpid()}",
                protocol=mqtt.MQTTv5,
            )
            if u.username:
                c.username_pw_set(u.username, u.password)
            if u.scheme == "mqtts":
                c.tls_set()
            c.reconnect_delay_set(min_delay=1, max_delay=10)
            try:
                c.connect(u.hostname or "localhost", u.port or 1883, keepalive=30)
            except OSError as e:
                raise BusError(f"message broker unreachable: {e}") from e
            c.loop_start()
            _client = c
        return _client


def publish(topic: str, payload: str, retain: bool = False, timeout_s: float = 5.0) -> None:
    info = _get().publish(topic, payload, qos=1, retain=retain)
    if info.rc != mqtt.MQTT_ERR_SUCCESS:
        raise BusError(f"publish to {topic} failed: {mqtt.error_string(info.rc)}")
    try:
        info.wait_for_publish(timeout_s)
    except (RuntimeError, ValueError) as e:
        raise BusError(f"publish to {topic} failed: {e}") from e
    if not info.is_published():
        raise BusError(f"broker did not confirm {topic} within {timeout_s:.0f} s")
    log.info("published %s", topic)
