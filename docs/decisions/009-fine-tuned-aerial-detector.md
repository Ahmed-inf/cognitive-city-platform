# 009. A detector fine-tuned for the aerial view

**Status:** accepted (day 1)

## Context
The COCO-trained detector that works on pole cameras found **0 vehicles** in the drone clip. COCO has almost no top-down views.

## Decision
Fine-tune the same YOLO11s on VisDrone2019-DET (drone footage, 10 classes), 50 epochs, 22 minutes on one RTX 4090; export to OpenVINO FP16; map its classes onto the same names, so the tracker and rules are unchanged. The edge uses it for drone frames only.

## Result
VisDrone val mAP50 0.378 (car 0.53 mAP50-95). On the drone clip: 3 cars and the jackknifed truck, 17 ms per frame on the NPU.

## Consequences
- The drone's verdict is about the scene (vehicles stopped, lanes blocked), not about people: small-person accuracy is low, and the policy forbids inferring injuries from the air anyway.
- Before production: fine-tune again on the city's own flights, and replace the research-only dataset and the AGPL model with properly licensed ones (`docs/models.md` §2).

## Evidence
`experiments/train_aerial.py`, `experiments/results/aerial_finetune.json`, `docs/img/drone_*`, `docs/img/models/`.
