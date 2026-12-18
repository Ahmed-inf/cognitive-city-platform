"""Draws what the edge node sees: zones, boxes, track ids, rule state, FPS."""

import cv2
import numpy as np

from edge_node.detector import COCO_PERSON, COCO_VEHICLES
from edge_node.tracking import Track

GREEN, AMBER, RED, CYAN, WHITE = (90, 200, 90), (40, 170, 245), (60, 60, 230), (200, 190, 40), (245, 245, 245)


def _label(img, text, x, y, color):
    (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
    cv2.rectangle(img, (x, y - th - 6), (x + tw + 6, y), color, -1)
    cv2.putText(img, text, (x + 3, y - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (20, 20, 20), 1, cv2.LINE_AA)


def draw(
    frame: np.ndarray,
    tracks: list[Track],
    road: np.ndarray | None,
    crosswalk: np.ndarray | None,
    flagged: set[int],
    banners: list[str],
    fps: float,
    infer_ms: float,
    device: str,
    t: float,
) -> np.ndarray:
    img = frame.copy()
    overlay = img.copy()
    if road is not None:
        cv2.fillPoly(overlay, [road.astype(np.int32)], (80, 80, 80))
    if crosswalk is not None:
        cv2.fillPoly(overlay, [crosswalk.astype(np.int32)], (160, 160, 40))
    img = cv2.addWeighted(overlay, 0.18, img, 0.82, 0)
    if road is not None:
        cv2.polylines(img, [road.astype(np.int32)], True, WHITE, 1, cv2.LINE_AA)

    for tr in tracks:
        if tr.class_id in COCO_VEHICLES and not tr.on_road:
            continue  # parked / off-road: not part of the scene we reason about
        x1, y1, x2, y2 = tr.box.astype(int)
        if tr.tid in flagged:
            color, state = RED, "INCIDENT"
        elif tr.still_since is not None:
            color, state = AMBER, "stopped"
        else:
            color, state = (CYAN if tr.class_id == COCO_PERSON else GREEN), ""
        name = "person" if tr.class_id == COCO_PERSON else COCO_VEHICLES.get(tr.class_id, "obj")
        cv2.rectangle(img, (x1, y1), (x2, y2), color, 2)
        _label(img, f"#{tr.tid} {name} {tr.conf:.2f} {state}".strip(), x1, max(y1, 18), color)

    hud = f"{device}  {fps:5.1f} FPS  infer {infer_ms:4.1f} ms  t={t:5.1f}s  tracks={len(tracks)}"
    cv2.rectangle(img, (0, 0), (img.shape[1], 26), (25, 25, 25), -1)
    cv2.putText(img, hud, (8, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.55, WHITE, 1, cv2.LINE_AA)
    for i, b in enumerate(banners[-3:]):
        y = img.shape[0] - 14 - 26 * i
        cv2.rectangle(img, (0, y - 20), (img.shape[1], y + 6), RED, -1)
        cv2.putText(img, b, (8, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, WHITE, 2, cv2.LINE_AA)
    return img
