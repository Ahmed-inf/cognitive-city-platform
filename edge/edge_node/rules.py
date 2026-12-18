"""Incident rules over tracks. Deterministic, cheap, measurable.

Each rule fires once per object (or pair) and reports how complete its pattern was.
The centre uses that to decide whether a vision-language model should look at the
keyframes (section 13.3 of the architecture proposal): the edge says *something*
happened, the centre decides *what*.
"""

from dataclasses import dataclass, field

import cv2
import numpy as np

from contracts import EventType
from edge_node.config import CameraConfig
from edge_node.detector import COCO_PERSON, COCO_VEHICLES
from edge_node.tracking import Track


@dataclass
class Hit:
    event_type: EventType
    track_ids: list[int]
    confidence: float
    description: str
    payload: dict = field(default_factory=dict)


def _polygon(points: list[tuple[float, float]], w: int, h: int) -> np.ndarray | None:
    return np.array([(x * w, y * h) for x, y in points], np.float32) if points else None


def _inside(poly: np.ndarray | None, pt: tuple[float, float], default: bool) -> bool:
    return default if poly is None else cv2.pointPolygonTest(poly, pt, False) >= 0


def _box_gap(a: np.ndarray, b: np.ndarray) -> float:
    dx = max(0.0, max(a[0], b[0]) - min(a[2], b[2]))
    dy = max(0.0, max(a[1], b[1]) - min(a[3], b[3]))
    return float(np.hypot(dx, dy))


class RuleEngine:
    def __init__(self, cam: CameraConfig, frame_w: int, frame_h: int):
        self.cam, self.r = cam, cam.rules
        self.road = _polygon(cam.road_zone, frame_w, frame_h)
        self.crosswalk = _polygon(cam.crosswalk_zone, frame_w, frame_h)
        self.fired: dict[str, set] = {}
        self.collided: set[int] = set()
        self.congested_since: float | None = None
        self.last_congestion: float = -1e9
        self.last_flow: float = -1e9
        self.last_drone_report: float = -1e9

    def _once(self, rule: str, key) -> bool:
        seen = self.fired.setdefault(rule, set())
        if key in seen:
            return False
        seen.add(key)
        return True

    def _update_states(self, t: float, tracks: list[Track]) -> None:
        r = self.r
        for tr in tracks:
            gp = tr.ground_point
            tr.on_road = _inside(self.road, gp, True)
            tr.in_crosswalk = _inside(self.crosswalk, gp, False)
            v = tr.speed()
            tr.peak_speed = max(tr.peak_speed, v)
            if v >= r.moving_speed:
                tr.last_moving_t = t
            disp = tr.max_displacement(r.still_window_s)
            if disp is not None and disp <= r.still_max_disp:
                tr.still_since = tr.still_since or t
            elif disp is not None:
                tr.still_since = None
            if tr.class_id == COCO_PERSON and tr.width / tr.height >= r.person_down_aspect:
                tr.lying_since = tr.lying_since or t
            else:
                tr.lying_since = None

    def step(self, t: float, tracks: list[Track]) -> list[Hit]:
        self._update_states(t, tracks)
        enabled, r, hits = set(self.cam.enabled_rules), self.r, []
        vehicles = [tr for tr in tracks if tr.class_id in COCO_VEHICLES and tr.on_road]
        people = [tr for tr in tracks if tr.class_id == COCO_PERSON]

        def stopped_for(tr: Track) -> float:
            return 0.0 if tr.still_since is None else t - tr.still_since

        def braked_hard(tr: Track) -> bool:
            """Seen moving shortly before it became still: the stop happened on camera."""
            return (
                tr.still_since is not None
                and tr.last_moving_t is not None
                and tr.still_since - r.decel_window_s - r.still_window_s <= tr.last_moving_t
            )

        if "collision_suspected" in enabled:
            for i, a in enumerate(vehicles):
                for b in vehicles[i + 1 :]:
                    if min(stopped_for(a), stopped_for(b)) < r.collision_persist_s:
                        continue
                    mean_h = (a.height + b.height) / 2
                    if _box_gap(a.box, b.box) / mean_h > r.collision_gap:
                        continue
                    if not (braked_hard(a) or braked_hard(b)):
                        continue
                    self.collided.update((a.tid, b.tid))
                    if self._once("collision", tuple(sorted((a.tid, b.tid)))):
                        hits.append(
                            Hit(
                                EventType.COLLISION_SUSPECTED,
                                [a.tid, b.tid],
                                round(min(a.conf, b.conf), 3),
                                f"Two vehicles ({COCO_VEHICLES[a.class_id]}, {COCO_VEHICLES[b.class_id]}) "
                                "stopped in contact after a sudden stop",
                                {
                                    "vehicles": [COCO_VEHICLES[a.class_id], COCO_VEHICLES[b.class_id]],
                                    "pattern_complete": True,
                                    "detector_confidence": [round(a.conf, 3), round(b.conf, 3)],
                                },
                            )
                        )

        if "stopped_vehicle" in enabled:
            for tr in vehicles:
                if tr.tid in self.collided:
                    continue  # already reported as part of a collision
                neighbours = [
                    o.tid
                    for o in vehicles
                    if o.tid != tr.tid and _box_gap(tr.box, o.box) / tr.height <= r.collision_gap
                ]
                # touching another vehicle: give the collision pattern time to complete first
                grace = r.collision_grace_s if neighbours else 0.0
                if stopped_for(tr) < r.stopped_persist_s + grace:
                    continue
                if self._once("stopped", tr.tid):
                    hits.append(
                        Hit(
                            EventType.STOPPED_VEHICLE,
                            [tr.tid],
                            round(tr.conf, 3),
                            f"{COCO_VEHICLES[tr.class_id].capitalize()} stopped in a live lane",
                            {
                                "vehicle": COCO_VEHICLES[tr.class_id],
                                "stopped_s": round(stopped_for(tr) + r.still_window_s, 1),
                                "stop_seen_on_camera": braked_hard(tr),
                                "touching_vehicles": len(neighbours),
                                # one vehicle, no second track: breakdown, crash or queue? -> VLM
                                "pattern_complete": False,
                                "detector_confidence": round(tr.conf, 3),
                            },
                        )
                    )

        if "congestion" in enabled:
            mean_speed = float(np.mean([tr.speed() for tr in vehicles])) if vehicles else 0.0
            jammed = len(vehicles) >= r.congestion_min_vehicles and mean_speed <= r.congestion_max_mean_speed
            self.congested_since = (self.congested_since or t) if jammed else None
            if (
                self.congested_since is not None
                and t - self.congested_since >= r.congestion_persist_s
                and t - self.last_congestion >= r.congestion_cooldown_s
            ):
                self.last_congestion = t
                hits.append(
                    Hit(
                        EventType.CONGESTION,
                        [tr.tid for tr in vehicles],
                        0.9,
                        f"Heavy congestion: {len(vehicles)} vehicles, mean speed {mean_speed:.2f} box-heights/s",
                        {"vehicles_on_road": len(vehicles), "mean_speed": round(mean_speed, 3)},
                    )
                )

        if "pedestrian_on_road" in enabled:
            for tr in people:
                on_lane = tr.on_road and not tr.in_crosswalk and self.road is not None
                if on_lane and t - tr.first_t >= r.pedestrian_persist_s and self._once("pedestrian", tr.tid):
                    hits.append(
                        Hit(
                            EventType.PEDESTRIAN_ON_ROAD,
                            [tr.tid],
                            round(tr.conf, 3),
                            "Pedestrian in a live lane outside the crosswalk",
                            {"detector_confidence": round(tr.conf, 3)},
                        )
                    )

        if "person_down" in enabled:
            for tr in people:
                lying = tr.lying_since is not None and t - tr.lying_since >= r.person_down_persist_s
                if lying and self._once("person_down", tr.tid):
                    hits.append(
                        Hit(
                            EventType.PERSON_DOWN,
                            [tr.tid],
                            round(tr.conf, 3),
                            "Person lying on the ground",
                            {"pattern_complete": False, "detector_confidence": round(tr.conf, 3)},
                        )
                    )

        if (
            "drone_verification" in enabled
            and t >= r.drone_first_report_s
            and t - self.last_drone_report >= r.drone_report_every_s
        ):
            seen = [tr for tr in tracks if t - tr.first_t >= r.drone_track_s]
            if seen:
                self.last_drone_report = t
                n_people = sum(tr.class_id == COCO_PERSON for tr in seen)
                n_veh = sum(tr.class_id in COCO_VEHICLES for tr in seen)
                n_stopped = sum(tr.class_id in COCO_VEHICLES and tr.still_since is not None for tr in seen)
                hits.append(
                    Hit(
                        EventType.DRONE_VERIFICATION,
                        [tr.tid for tr in seen],
                        round(float(np.mean([tr.conf for tr in seen])), 3),
                        f"Drone sees {n_people} person(s), {n_veh} vehicle(s), {n_stopped} stopped",
                        {"persons": n_people, "vehicles": n_veh, "stopped_vehicles": n_stopped},
                    )
                )
        return hits

    def flow(self, t: float, tracks: list[Track]) -> Hit | None:
        """Periodic traffic count: context for the agents, never opens an incident."""
        if self.cam.source_type != "camera" or t - self.last_flow < self.r.flow_every_s:
            return None
        self.last_flow = t
        vehicles = [tr for tr in tracks if tr.class_id in COCO_VEHICLES and tr.on_road]
        speeds = [tr.speed() for tr in vehicles]
        return Hit(
            EventType.TRAFFIC_FLOW,
            [],
            1.0,
            f"{len(vehicles)} vehicles on the road zone",
            {
                "vehicles_on_road": len(vehicles),
                "stopped": sum(tr.still_since is not None for tr in vehicles),
                "mean_speed": round(float(np.mean(speeds)), 3) if speeds else 0.0,
            },
        )
