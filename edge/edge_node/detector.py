"""YOLO11 object detector on OpenVINO.

Runs the exported OpenVINO IR (static 1x3x640x640) on NPU, GPU or CPU. Pre- and
post-processing are done here with NumPy/OpenCV, so the edge node does not need
PyTorch or the Ultralytics package at runtime.
"""

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
import openvino as ov
import yaml

# Canonical classes used by the tracker and the rules (COCO ids, so the COCO model needs no mapping).
COCO_PERSON = 0
COCO_VEHICLES = {2: "car", 3: "motorcycle", 5: "bus", 7: "truck"}

# Any model's class names -> canonical id. Lets the rules run unchanged on a COCO model
# (pole cameras) and a VisDrone model (top-down drone views). Unlisted classes are dropped.
CANONICAL = {
    "person": COCO_PERSON,
    "pedestrian": COCO_PERSON,
    "people": COCO_PERSON,
    "car": 2,
    "van": 2,
    "motorcycle": 3,
    "motor": 3,
    "bus": 5,
    "truck": 7,
}


def class_map(model_xml: Path, n_classes: int) -> np.ndarray:
    """model class index -> canonical id (-1 = ignore), from the metadata.yaml Ultralytics exports."""
    meta = model_xml.parent / "metadata.yaml"
    names = yaml.safe_load(meta.read_text(encoding="utf-8"))["names"] if meta.exists() else {}
    lut = np.full(n_classes, -1, np.int32)
    for i in range(n_classes):
        lut[i] = CANONICAL.get(str(names.get(i, "")).lower(), -1) if names else i
    return lut


@dataclass
class Detections:
    xyxy: np.ndarray  # (N, 4) float32, pixel coordinates in the original frame
    confidence: np.ndarray  # (N,) float32
    class_id: np.ndarray  # (N,) int32

    @classmethod
    def empty(cls) -> "Detections":
        return cls(np.zeros((0, 4), np.float32), np.zeros(0, np.float32), np.zeros(0, np.int32))

    def __len__(self) -> int:
        return len(self.confidence)


class Detector:
    def __init__(
        self,
        model_xml: str | Path,
        device: str = "NPU",
        conf: float = 0.3,
        iou: float = 0.5,
        classes: set[int] | None = None,
        cache_dir: str | Path = "models/ov_cache",
    ):
        core = ov.Core()
        # The NPU compiles the graph on first use; caching makes later starts take ~1 s.
        core.set_property({"CACHE_DIR": str(cache_dir)})
        model = core.read_model(str(model_xml))
        _, _, self.in_h, self.in_w = model.input(0).get_shape()
        self.compiled = core.compile_model(model, device, {"PERFORMANCE_HINT": "LATENCY"})
        self.request = self.compiled.create_infer_request()
        self.device = device
        self.device_name = core.get_property(device.split(":")[0].split(".")[0], "FULL_DEVICE_NAME")
        self.conf, self.iou = conf, iou
        self.classes = classes
        n_classes = model.output(0).get_partial_shape()[1].get_length() - 4
        self.lut = class_map(Path(model_xml), n_classes)

    def _letterbox(self, frame: np.ndarray) -> tuple[np.ndarray, float, tuple[int, int]]:
        h, w = frame.shape[:2]
        scale = min(self.in_w / w, self.in_h / h)
        nw, nh = round(w * scale), round(h * scale)
        resized = cv2.resize(frame, (nw, nh), interpolation=cv2.INTER_LINEAR)
        top, left = (self.in_h - nh) // 2, (self.in_w - nw) // 2
        canvas = np.full((self.in_h, self.in_w, 3), 114, np.uint8)
        canvas[top : top + nh, left : left + nw] = resized
        return canvas, scale, (left, top)

    def __call__(self, frame_bgr: np.ndarray) -> Detections:
        img, scale, (pad_x, pad_y) = self._letterbox(frame_bgr)
        blob = img[:, :, ::-1].transpose(2, 0, 1)[None].astype(np.float32) / 255.0
        out = self.request.infer({0: blob})[self.compiled.output(0)]  # (1, 4 + classes, 8400)
        preds = out[0].T
        scores = preds[:, 4:]
        raw_cls = scores.argmax(1)
        conf = scores[np.arange(len(raw_cls)), raw_cls]
        cls = self.lut[raw_cls]  # model class -> canonical class (-1 = not used)
        keep = (conf >= self.conf) & (cls >= 0)
        if self.classes is not None:
            keep &= np.isin(cls, list(self.classes))
        if not keep.any():
            return Detections.empty()
        boxes, conf, cls = preds[keep, :4], conf[keep], cls[keep]

        # cx, cy, w, h in letterbox space -> x, y, w, h in the original frame
        xywh = np.empty_like(boxes)
        xywh[:, 0] = (boxes[:, 0] - boxes[:, 2] / 2 - pad_x) / scale
        xywh[:, 1] = (boxes[:, 1] - boxes[:, 3] / 2 - pad_y) / scale
        xywh[:, 2] = boxes[:, 2] / scale
        xywh[:, 3] = boxes[:, 3] / scale
        idx = cv2.dnn.NMSBoxesBatched(xywh.tolist(), conf.tolist(), cls.tolist(), self.conf, self.iou)
        idx = np.asarray(idx, dtype=np.int64).reshape(-1)
        xywh, conf, cls = xywh[idx], conf[idx], cls[idx]

        h, w = frame_bgr.shape[:2]
        xyxy = np.stack([xywh[:, 0], xywh[:, 1], xywh[:, 0] + xywh[:, 2], xywh[:, 1] + xywh[:, 3]], 1)
        xyxy[:, [0, 2]] = xyxy[:, [0, 2]].clip(0, w - 1)
        xyxy[:, [1, 3]] = xyxy[:, [1, 3]].clip(0, h - 1)
        return Detections(xyxy.astype(np.float32), conf.astype(np.float32), cls.astype(np.int32))
