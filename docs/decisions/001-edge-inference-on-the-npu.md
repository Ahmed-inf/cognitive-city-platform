# 001. Detection runs at the edge, on the Intel NPU, with OpenVINO

**Status:** accepted (day 1, re-measured day 3)

## Context
A city has thousands of cameras. Sending their video to a central GPU farm costs bandwidth, adds delay, and moves footage of the public out of the place it was recorded (PDPL and NCA data rules). The detector has to keep up with the camera (24–30 fps) on hardware that can sit in a roadside cabinet. Intel Core Ultra machines have three engines: CPU, iGPU and an NPU built for sustained low-power inference.

## Decision
Each edge box runs YOLO11s converted to OpenVINO FP16 IR on the **NPU**, followed by ByteTrack and readable rules. Only small, typed events (`CityEvent`) and, on request, keyframes leave the box. Video never does.

The edge program runs natively on the host OS because the NPU is not visible inside WSL2 on this hardware (measured: OpenVINO lists only `['CPU']` there). That matches production anyway: the edge box and the operations centre are different machines.

## Alternatives considered
| Option | Why not |
|---|---|
| Stream video to the centre and detect there | Bandwidth per camera, latency, data leaves the site, a central single point of failure |
| Detect on the iGPU | Works (20.8 ms, 34.4 FPS) and is the fallback device; the NPU leaves the iGPU free for a small vision model and video decoding |
| NVIDIA Jetson / DeepStream | Equivalent technically (we know it); the customer's platform is Intel, so the design uses Intel's stack end to end |
| DL Streamer pipeline instead of a Python loop | The production path (see 012). For a prototype a 300-line Python loop is easier to test and explain; both publish the same events |

## Consequences
- 19–20 ms per frame and 36.6 FPS for the whole pipeline on one NPU: faster than the camera, at low power.
- The device is one setting (`--device NPU|GPU|CPU`), so a box without an NPU still works.
- Rules are code with per-camera thresholds, unit-tested; they explain every event they raise.

## Evidence
`docs/models.md` §1; edge tests (`edge/tests/`).
