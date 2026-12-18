# Model cards

Every model the platform runs, what it is for, where it runs, how well it does on this project's data, and what it must not be trusted with. All numbers were measured on the development machine (Intel Core Ultra, Arrow Lake: CPU, Arc iGPU and AI Boost NPU; training on one RTX 4090). The pictures are in `docs/img/` and `docs/img/models/`.

| Model | Job | Runs on | Licence |
|---|---|---|---|
| YOLO11s, COCO | Vehicles and people in pole-camera video | Edge, Intel NPU (OpenVINO FP16) | AGPL-3.0 (Ultralytics) |
| YOLO11s, fine-tuned on VisDrone | The same, seen from a drone | Edge, Intel NPU (OpenVINO FP16) | AGPL-3.0; dataset for research use |
| ByteTrack (Roboflow `trackers`) | Keeps one id per vehicle across frames | Edge CPU | Apache-2.0 |
| MiniLM-L6 cross-encoder | Re-ranks policy clauses for a question | Centre CPU (OpenVINO) | Apache-2.0 |
| gemini-embedding-2 | Turns clauses and questions into vectors | Google API | Commercial API |
| gemini-4-hydrogen | The four incident agents; reading keyframes | Google API | Commercial API |
| gemini-3.5-flash | Operator assistant; fallback for the agents | Google API | Commercial API |

---

## 1. YOLO11s (COCO) — pole cameras

**What it does.** Finds cars, motorcycles, buses, trucks and people in each frame of a fixed camera. Everything after it is code: ByteTrack follows each vehicle, and readable rules turn tracks into events (stopped vehicle, collision, congestion, pedestrian on the road, person down).

**Why this model.** It is small enough to run at camera frame rate on the NPU while leaving the CPU and iGPU free, and its COCO classes already cover road users, so no training was needed for the pole view. On the NPU, YOLO11n and YOLO11s took the same time (about 20 ms), so the more accurate 11s was chosen.

| Measured on the NPU, 1280×720 clip at 24 fps | |
|---|---|
| Inference | 19–20 ms per frame |
| Whole pipeline (decode, detect, track, rules, encode) | 36.6 FPS, faster than the camera |
| Same model on the Arc iGPU | 20.8 ms, 34.4 FPS |
| Uploaded clip (642 frames) | 19.2 s, 33.4 FPS, p50 19.1 ms |

Settings: confidence 0.30, NMS IoU 0.5, input 640, FP16 OpenVINO IR.

![Pole camera, YOLO11s on the NPU](img/fixed_cam_yolo11s.jpg)

**Known limits.**
- Small or far objects at odd angles are missed. On the truck clip, the jackknifed truck itself is not detected; the camera still reports the stopped vehicles around it, and the drone view confirms the truck. This is the platform's "ambiguous event" path, not a hidden failure.
- COCO was trained on everyday photos, not Saudi roads at night, in dust or in heat haze. Before production, measure it on the city's own footage per camera, and fine-tune if needed.
- The rules' thresholds (for example 12 vehicles averaging under 0.3 box-heights per second for 20 s means congestion) are set per camera at commissioning (`edge/edge_node/config.py`).

---

## 2. YOLO11s fine-tuned on VisDrone — the drone's view

**Why it exists.** The COCO model sees **nothing** from directly above. Measured on the drone clip: 0 vehicles. COCO has almost no top-down vehicles. VisDrone has 6,471 training images taken from drones over Chinese cities, with cars, vans, trucks, buses, people and two-wheelers labelled.

| Training | |
|---|---|
| Start | COCO-pretrained YOLO11s |
| Data | VisDrone2019-DET train; evaluated on val (548 images) |
| Run | 50 epochs, 640 px, batch 32, mixed precision; 22 minutes on an RTX 4090 |
| Export | OpenVINO FP16 IR (`models/yolo11s_visdrone_fp16_openvino_model`) |
| Script | `experiments/train_aerial.py`; results in `experiments/results/aerial_finetune.json` |

| VisDrone val | mAP50 | mAP50-95 |
|---|---|---|
| All 10 classes | **0.378** | 0.221 |
| car | | 0.532 |
| bus | | 0.377 |
| van | | 0.302 |
| truck | | 0.240 |
| pedestrian | | 0.182 |

Small people and two-wheelers seen from 60 m or more are hard for any detector of this size; cars and buses, which verification needs most, are the strongest classes.

| On the drone clip | COCO model | Fine-tuned |
|---|---|---|
| Vehicles found | 0 | 3 cars and the jackknifed truck |
| Speed on the NPU | | 17 ms, 39 FPS |

![COCO model from above: nothing](img/drone_coco_yolo11s.jpg)
![Fine-tuned model, same frame](img/drone_visdrone_yolo11s.jpg)

Training curves, precision–recall and the confusion matrix:

![Training curves](img/models/visdrone_training_curves.png)
![Precision-recall by class](img/models/visdrone_pr_curve.png)
![Normalised confusion matrix](img/models/visdrone_confusion_matrix.png)

Validation predictions (VisDrone val images, shown for evaluation only):

![Validation predictions](img/models/visdrone_val_predictions.jpg)

**How it is used.** Only on drone frames (`drone_model` in the edge configuration). Its classes are mapped onto the same canonical names as the COCO model, so the tracker and rules are unchanged. A verification flight reports one verdict after at least 10 s over the scene, counting only objects tracked for 2 s or more (KB-03 §12.1, §5.3).

**Known limits.**
- VisDrone's cities, cars and camera heights differ from Riyadh's. Collect and label a few hundred frames from the city's own flights before relying on counts.
- Person and two-wheeler accuracy is low (mAP50-95 under 0.2). The drone confirms that a scene matches the report; it does not count casualties. KB-03 Part B says the same.
- **Licences.** VisDrone is published for research use, and Ultralytics YOLO is AGPL-3.0. A production deployment needs either an Ultralytics enterprise licence or a permissively licensed detector, and training data the city has the rights to. This is the first item of the production plan.

---

## 3. ByteTrack — one id per vehicle

Not a learned model: it associates detections between frames using motion (a Kalman filter) and box overlap, including low-confidence boxes that other trackers throw away. That second pass is what keeps a partly hidden car's id through a crash. We use the maintained Roboflow `trackers` package after `supervision` 0.33 removed its copy. Settings: tracks start at 0.45 confidence and survive 2 s without a detection.

Why it matters: every rule is about a vehicle over time ("moving, then stopped hard, now touching another"). Without stable ids there is no collision rule.

---

## 4. MiniLM-L6 cross-encoder — re-ranking policy clauses

`cross-encoder/ms-marco-MiniLM-L6-v2`, 22 M parameters, converted to OpenVINO and run on CPU. It reads the question and one clause together and scores how well the clause answers it. Embeddings, by contrast, compare two separately made vectors.

| Measured | |
|---|---|
| Re-score 20 candidates | 66–72 ms (median, CPU) |
| Compile at start | 110 ms |
| Retrieval without the Gemini embedding (BM25 + this model) | MRR@10 0.85, against 0.57 for plain full-text search |

**Why it is in the pipeline.** On the 46 labelled questions it ties with the embedding alone. It is there for resilience: if the embedding API is unreachable, retrieval keeps most of its quality, entirely on the city's own hardware. The files are pinned by SHA-256 (`centre/cognicity/rerank.py`).

**Limits.** English only, trained on web search questions (MS MARCO, whose terms restrict commercial use: legal check before production). Arabic policy text needs a multilingual re-ranker (for example a BGE or mE5 re-ranker), measured on the same question set first.

---

## 5. gemini-embedding-2 — clause vectors

768-dimension vectors for the 200 policy clauses and for each question, stored in Postgres (pgvector). At 200 clauses an exact scan is fast, so there is no approximate index yet; add HNSW when the corpus reaches tens of thousands of clauses. Clauses are embedded once at ingestion; a question costs one call (about 30 ms each, batched). On the labelled questions, dense retrieval alone reaches Hit@1 0.93, MRR@10 0.96. Full results: `experiments/retrieval/RESULTS.md`.

**Sovereign option.** The embedding model sits behind one interface. An on-premises multilingual embedding model (for example bge-m3 on OpenVINO Model Server) can replace it. Re-embed the corpus and re-run the same evaluation before switching.

---

## 6. gemini-4-hydrogen and gemini-3.5-flash — reasoning

| Where | Model | What it decides | What it does **not** decide |
|---|---|---|---|
| Perception | gemini-4-hydrogen | Reads citizen and 911 text into a structured observation; reads keyframes when the camera rules are unsure | Detection, tracking, counting (the edge does that) |
| Investigation | gemini-4-hydrogen | Which tools to call (nearby events, sensor history, traffic flow, weather), what the evidence means, how events relate | Confidence: computed by log-odds fusion in code |
| Planning | gemini-4-hydrogen | Incident type, situation, actions, each citing policy clauses it retrieved | Minimum severity, mandatory responders, what needs approval: checked in code against the policy, and the plan is repaired if it misses one |
| Coordination | gemini-4-hydrogen | Messages to each agency and the public advisory, in the standard's format | Sending anything that needs approval: that waits for the duty officer |
| Assistant | gemini-3.5-flash | Answers operator questions from the procedures and the incident record | Any action: it is read-only |

Measured: alert to approval card in 45–62 s (perception about 3–9 s, investigation 6–10 s, planning 14 s, coordination 21–24 s); the assistant answers a two-part question in 12–15 s with every citation retrieved.

**Guards around the model.** Structured output validated by Pydantic, with one repair attempt; a citation the retriever never returned is dropped and shown struck through; back-off, then a fallback model, then a circuit breaker so a dead model is not retried on every call; rule-based templates for investigation, planning and coordination if no model answers at all (KB-05 §7.1). See `docs/decisions/` for the reasons.

**Sovereign option.** The same interface takes a locally hosted model (OpenVINO Model Server or vLLM on Xeon or Arc). Smaller local models need the policy check and repair loop even more; the evaluation in `experiments/` is how to compare them.
