"""Tools the Investigation agent may call (at most 4 calls per run).

Plain functions over the event store and the city map, bound to the incident's place
and time. The model chooses which to call; our code runs them and returns small JSON.
"""

from datetime import datetime, timedelta

from google.genai import types

from cognicity import geo, incidents
from contracts import is_trigger


def _ago(ts: str, ref: datetime) -> int:
    return int((ref - datetime.fromisoformat(ts)).total_seconds())


class InvestigationTools:
    def __init__(
        self,
        lat: float,
        lon: float,
        ref_time: datetime,
        own_event_ids: set[str],
        incident_id: str | None = None,
    ):
        self.lat, self.lon, self.ref, self.own = lat, lon, ref_time, own_event_ids
        self.incident_id = incident_id

    def nearby_events(self, radius_m: int = 1500, minutes: int = 30) -> dict:
        """Everything else happening around this incident, of any type: other incidents and the
        trigger events that are not part of this one, with distance and direction. This is for cause
        and effect, not for counting: the queue behind one crash where sudden braking causes another
        (a secondary collision, KB-01 §7.2), or a stalled vehicle that explains the congestion."""
        radius_m, minutes = min(max(int(radius_m), 100), 3000), min(max(int(minutes), 1), 120)
        since, until = self.ref - timedelta(minutes=minutes), self.ref + timedelta(minutes=5)
        evs = [
            e
            for e in incidents.events_near(self.lat, self.lon, since, until, radius_m, self.own)
            if is_trigger(e["event_type"])
        ]
        owner = incidents.incident_of([e["event_id"] for e in evs])
        events = [
            {
                "event_id": e["event_id"],
                "source": f"{e['source_type']}:{e['source_id']}",
                "type": e["event_type"],
                **self._where(e["location"]["lat"], e["location"]["lon"]),
                "seconds_before_incident": _ago(e["timestamp"], self.ref),
                "incident_id": owner.get(e["event_id"]),
                "description": (e.get("description") or "")[:160],
            }
            for e in evs
        ][-12:]
        others = [
            {
                "incident_id": o["incident_id"],
                "type": o["type"] or "not yet classified",
                "severity": o["severity"],
                "status": o["status"],
                "location": o["location_name"],
                **self._where(o["lat"], o["lon"]),
                "opened_seconds_before_incident": int((self.ref - o["created_at"]).total_seconds()),
                "events": o["events"],
            }
            for o in incidents.incidents_near(self.lat, self.lon, since, until, radius_m, self.incident_id)
        ][:8]
        if not events and not others:
            return {"result": f"nothing else within {radius_m} m in the last {minutes} minutes"}
        return {"other_incidents": others, "events": events}

    def _where(self, lat: float, lon: float) -> dict:
        return {
            "distance_m": round(geo.distance_m(self.lat, self.lon, lat, lon)),
            "direction": geo.direction(self.lat, self.lon, lat, lon),
        }

    def sensor_history(self, minutes: int = 30) -> list[dict]:
        """Readings from roadside sensors within 1 km: peak value per metric and how many readings
        were over the alert threshold (KB-03 §2.2 needs two consecutive readings)."""
        minutes = min(int(minutes), 120)
        evs = incidents.events_near(
            self.lat,
            self.lon,
            self.ref - timedelta(minutes=minutes),
            self.ref + timedelta(minutes=5),
            1000,
            set(),
        )
        stats: dict[tuple, dict] = {}
        for e in evs:
            if e["source_type"] != "sensor":
                continue
            p = e.get("payload", {})
            key = (e["source_id"], p.get("metric", "?"))
            st = stats.setdefault(
                key,
                {
                    "sensor": key[0],
                    "metric": key[1],
                    "unit": p.get("unit", ""),
                    "threshold": p.get("threshold"),
                    "peak": None,
                    "readings": 0,
                    "over": 0,
                },
            )
            v = p.get("value")
            if v is not None:
                st["readings"] += 1
                st["peak"] = v if st["peak"] is None else max(st["peak"], v)
                if st["threshold"] is not None and v >= st["threshold"]:
                    st["over"] += 1
            st["over"] = max(st["over"], p.get("consecutive_over", 0))
        return list(stats.values()) or [{"result": "no sensor readings within 1 km"}]

    def traffic_flow(self, minutes: int = 10) -> list[dict]:
        """Vehicle counts and speeds reported by cameras near the incident."""
        minutes = min(int(minutes), 60)
        evs = incidents.events_near(
            self.lat,
            self.lon,
            self.ref - timedelta(minutes=minutes),
            self.ref + timedelta(minutes=5),
            800,
            set(),
        )
        flows = [
            {
                "camera": e["source_id"],
                "seconds_before_incident": _ago(e["timestamp"], self.ref),
                "vehicles": e.get("payload", {}).get("vehicles_on_road"),
                "stopped": e.get("payload", {}).get("stopped"),
                "mean_speed": e.get("payload", {}).get("mean_speed"),
            }
            for e in evs
            if e["event_type"] in ("traffic_flow", "congestion")
        ]
        return flows[-8:] or [{"result": "no camera traffic data nearby"}]

    def weather(self) -> dict:
        """Current wind and visibility; the upwind side is where responders approach smoke from."""
        return geo.weather()

    def functions(self) -> dict:
        return {
            "nearby_events": self.nearby_events,
            "sensor_history": self.sensor_history,
            "traffic_flow": self.traffic_flow,
            "weather": self.weather,
        }


DECLARATIONS = [
    types.FunctionDeclaration(
        name="nearby_events",
        description="What else is happening around this incident, of any type: other incidents (type, severity, "
        "status) and reports from cameras, sensors, 911, citizens and drones that are not part of this incident, "
        "with distance and direction. Use it to find cause and effect, e.g. a queue from one crash that led to a "
        "secondary collision, or a stalled vehicle behind congestion.",
        parameters_json_schema={
            "type": "object",
            "properties": {
                "radius_m": {"type": "integer", "default": 1500, "description": "100 to 3000"},
                "minutes": {"type": "integer", "default": 30, "description": "look-back, 1 to 120"},
            },
        },
    ),
    types.FunctionDeclaration(
        name="sensor_history",
        description="Roadside sensor readings within 1 km (smoke, CO, PM2.5, PM10): peak values and how many "
        "readings were over the alert threshold. Use to check that a sensor alarm is sustained, not a spike.",
        parameters_json_schema={
            "type": "object",
            "properties": {"minutes": {"type": "integer", "default": 30}},
        },
    ),
    types.FunctionDeclaration(
        name="traffic_flow",
        description="Recent vehicle counts and speeds from cameras near the incident. Use to check whether traffic "
        "is actually disrupted.",
        parameters_json_schema={
            "type": "object",
            "properties": {"minutes": {"type": "integer", "default": 10}},
        },
    ),
    types.FunctionDeclaration(
        name="weather",
        description="Current wind direction and speed, temperature and visibility.",
        parameters_json_schema={"type": "object", "properties": {}},
    ),
]
