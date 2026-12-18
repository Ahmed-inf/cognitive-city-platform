"""Fine-tune YOLO11s for top-down drone footage on VisDrone2019-DET, then export it for the NPU.

Why: the COCO-trained YOLO11s detects zero vehicles in our top-down drone clip
(hwy_drone_verify.mp4), because COCO has almost no overhead views. VisDrone is the
standard aerial benchmark (Tianjin University; 6,471 train / 548 val images, 10 classes).
Licence: research use; we use it for this prototype only and do not redistribute it.

Train on the RTX 4090 (PyTorch/CUDA), deploy on the Intel NPU (OpenVINO IR).

  cd experiments
  uv run python train_aerial.py              # download (~2 GB, first run), train, validate, export
  uv run python train_aerial.py --export-only
"""

import argparse
import json
import shutil
from pathlib import Path

import yaml
from ultralytics import YOLO
from ultralytics.utils.checks import check_yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DATA_DIR = HERE / "data" / "VisDrone"
RUN_DIR = HERE / "runs"
RUN_NAME = "visdrone_yolo11s"
OUT_MODEL = ROOT / "models" / "yolo11s_visdrone_fp16_openvino_model"
RESULTS = HERE / "results" / "aerial_finetune.json"


def dataset_yaml() -> Path:
    """Ultralytics' VisDrone.yaml (with its download + label conversion script), pointed at experiments/data."""
    cfg = yaml.safe_load(Path(check_yaml("VisDrone.yaml")).read_text(encoding="utf-8"))
    cfg["path"] = str(DATA_DIR)
    out = HERE / "data" / "visdrone.yaml"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", type=int, default=50)
    ap.add_argument("--batch", type=int, default=32)
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--export-only", action="store_true")
    args = ap.parse_args()

    data = dataset_yaml()
    best = RUN_DIR / RUN_NAME / "weights" / "best.pt"

    if not args.export_only:
        model = YOLO(str(ROOT / "models" / "yolo11s.pt"))  # COCO-pretrained start
        model.train(
            data=str(data),
            epochs=args.epochs,
            imgsz=args.imgsz,
            batch=args.batch,
            device=0,
            workers=8,
            patience=15,
            seed=0,
            deterministic=True,
            project=str(RUN_DIR),
            name=RUN_NAME,
            exist_ok=True,
            plots=True,
            verbose=False,
        )

    model = YOLO(str(best))
    val = model.val(
        data=str(data), imgsz=args.imgsz, batch=16, device=0, split="val", plots=False, verbose=False
    )
    metrics = {
        "dataset": "VisDrone2019-DET val (548 images)",
        "model": "YOLO11s, COCO-pretrained, fine-tuned on VisDrone train",
        "imgsz": args.imgsz,
        "epochs_requested": args.epochs,
        "mAP50": round(float(val.box.map50), 4),
        "mAP50_95": round(float(val.box.map), 4),
        "per_class_mAP50_95": {model.names[i]: round(float(m), 4) for i, m in enumerate(val.box.maps)},
    }

    # Static 640x640 FP16 IR: what the NPU needs.
    exported = Path(model.export(format="openvino", half=True, imgsz=args.imgsz, dynamic=False))
    if OUT_MODEL.exists():
        shutil.rmtree(OUT_MODEL)
    shutil.copytree(exported, OUT_MODEL)
    for xml in OUT_MODEL.glob("*.xml"):
        xml.rename(OUT_MODEL / "yolo11s_visdrone.xml")
    for b in OUT_MODEL.glob("*.bin"):
        b.rename(OUT_MODEL / "yolo11s_visdrone.bin")
    metrics["openvino_model"] = str(OUT_MODEL.relative_to(ROOT))

    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    RESULTS.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
