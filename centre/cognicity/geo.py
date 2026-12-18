"""The city map: named locations, sensors, facilities, pre-approved diversions, weather."""

import json
import math
from functools import lru_cache

from cognicity.config import get_settings

COMPASS = ["north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west"]


def direction(lat1: float, lon1: float, lat2: float, lon2: float) -> str:
    """Compass direction (8 points) from point 1 to point 2: initial great-circle bearing."""
    p1, p2, dl = math.radians(lat1), math.radians(lat2), math.radians(lon2 - lon1)
    x = math.sin(dl) * math.cos(p2)
    y = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return COMPASS[round(((math.degrees(math.atan2(x, y)) + 360) % 360) / 45) % 8]


@lru_cache
def city() -> dict:
    with open(get_settings().geo_path, encoding="utf-8") as f:
        return json.load(f)


def distance_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance (haversine)."""
    r = 6_371_000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def location(location_id: str | None) -> dict | None:
    if not location_id:
        return None
    loc = city()["locations"].get(location_id)
    return {"id": location_id, **loc} if loc else None


def nearest_location(lat: float, lon: float) -> dict:
    best = min(city()["locations"].items(), key=lambda kv: distance_m(lat, lon, kv[1]["lat"], kv[1]["lon"]))
    return {"id": best[0], **best[1]}


def diversions(location_id: str | None) -> list[str]:
    return list(city().get("diversions", {}).get(location_id or "", []))


def nearest_facilities(lat: float, lon: float, kind: str, n: int = 2) -> list[dict]:
    out = [
        {**f, "distance_km": round(distance_m(lat, lon, f["lat"], f["lon"]) / 1000, 1)}
        for f in city()["facilities"]
        if f["type"] == kind
    ]
    return sorted(out, key=lambda f: f["distance_km"])[:n]


def weather() -> dict:
    w = dict(city().get("weather", {}))
    if "wind_from_deg" in w:
        w["wind_from"] = COMPASS[round(w["wind_from_deg"] / 45) % 8]
        w["approach_from"] = w["wind_from"]  # upwind = the side the wind comes from (KB-03 §5.1)
    return w
