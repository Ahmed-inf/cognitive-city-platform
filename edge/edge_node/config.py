"""Per-camera configuration, set once when a camera is commissioned.

Zones are polygons in normalised image coordinates (0..1), so they survive a change
of stream resolution. Without a road zone, cars parked beside the road look "stopped".
"""

from dataclasses import dataclass, field
from pathlib import Path

import yaml


@dataclass
class RuleConfig:
    # stopped vehicle: centre moves less than `still_max_disp` box-heights over `still_window_s`
    still_window_s: float = 3.0
    still_max_disp: float = 0.25
    stopped_persist_s: float = 2.0
    # collision: two stopped vehicles touching, at least one braked hard just before
    collision_gap: float = 0.15  # max gap between boxes, as a fraction of the mean box height
    moving_speed: float = 0.8  # box-heights per second that counts as "was moving"
    decel_window_s: float = 3.0  # the hard stop must happen within this long before stillness
    collision_persist_s: float = 2.0
    collision_grace_s: float = (
        2.0  # a stopped vehicle touching another waits this long for the collision rule
    )
    # congestion: many vehicles on the road zone, all slow, for a while
    congestion_min_vehicles: int = 12
    congestion_max_mean_speed: float = 0.3
    congestion_persist_s: float = 20.0
    congestion_cooldown_s: float = 120.0
    # people
    pedestrian_persist_s: float = 1.5
    person_down_aspect: float = 1.3  # box width / height above this reads as lying down
    person_down_persist_s: float = 2.0
    # context event cadence (traffic counts for the agents' tools)
    flow_every_s: float = 10.0
    # drone verdict: KB-03 12.1 hover and stream >= 10 s first; 5.3 >= 2 s of continuous tracking
    drone_first_report_s: float = 0.0  # patrol default: report as soon as something is tracked
    drone_report_every_s: float = 15.0  # a verification flight sets this high: one verdict per flight
    drone_track_s: float = 2.0


@dataclass
class CameraConfig:
    camera_id: str
    location_id: str
    location_name: str
    lat: float
    lon: float
    source_type: str = "camera"  # "camera" or "drone"
    model: str | None = None  # OpenVINO IR for this view; None = the edge default (COCO)
    road_zone: list[tuple[float, float]] = field(default_factory=list)  # empty = whole frame
    crosswalk_zone: list[tuple[float, float]] = field(default_factory=list)
    rules: RuleConfig = field(default_factory=RuleConfig)
    enabled_rules: list[str] = field(
        default_factory=lambda: ["stopped_vehicle", "collision_suspected", "congestion", "pedestrian_on_road"]
    )

    @classmethod
    def load(cls, path: str | Path) -> "CameraConfig":
        raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
        rules = RuleConfig(**(raw.pop("rules", None) or {}))
        zones = raw.pop("zones", None) or {}
        return cls(
            **raw,
            rules=rules,
            road_zone=[tuple(p) for p in zones.get("road", [])],
            crosswalk_zone=[tuple(p) for p in zones.get("crosswalk", [])],
        )
