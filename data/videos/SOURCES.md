# Video clips: where they come from and what uses them

Six short H.264 clips, committed so that a fresh checkout can run every scenario. The originals
are kept outside the repository (`vids/`, ignored by git); these are re-encodes trimmed to the
part that matters. Nothing here is live CCTV: the clips are stand-ins until a city provides
its own cameras.

| File | Format | Used as | Configured in | Source |
|---|---|---|---|---|
| `hwy_fixed_cam.mp4` | 1280×720, 24 fps, 27 s | Stands for pole camera `cam-err-14-01` at the Eastern Ring Rd / Khurais Rd interchange: a jackknifed truck. Upload it in the console (Video upload, that camera) to run it through the edge; `docs/evidence/upload/` is this clip | noted as the camera's `clip` in `data/geo/riyadh.json`; profile `edge/cameras/cam-err-14-01.yaml` | Pexels 12753261 |
| `khurais_exit14_fixed.mp4` | 720×1280 (portrait), 30 fps, 20 s | Stands for the second camera at the same interchange, `cam-khurais-14-01`; uploaded the same way | noted as the camera's `clip` in `data/geo/riyadh.json`; profile `edge/cameras/cam-khurais-14-01.yaml` | Recorded in Riyadh, supplied by the project owner |
| `intersection_responders_drone.mp4` | 1280×720, 24 fps, 35 s | The drone's view at Intersection A in replay mode, and at any location without its own clip | `data/geo/riyadh.json` (`drone.replay_clips`), `edge-node serve --replay-clip` | Pexels 4686100 |
| `riyadh_drone_patrol.mp4` | 1280×720, 30 fps, 14 s | The drone's view at Intersection B in replay mode: normal traffic, which is why the unconfirmed-report scenario ends as a false alarm | `data/geo/riyadh.json` (`drone.replay_clips`) | Recorded in Riyadh, supplied by the project owner; rotated 90° and converted from HDR to SDR |
| `hwy_drone_verify.mp4` | 1280×720, 24 fps, 36 s | The drone's view at the interchange in replay mode: top-down on the truck. Also the clip that showed COCO weights see no vehicles from above (`docs/models.md`) | `data/geo/riyadh.json` (`drone.replay_clips`) | Pexels 12901485 and 12753260 |
| `hwy_drone_approach.mp4` | 1280×720, 24 fps, 22 s | Not used by any scenario or configuration; a spare drone approach to the same truck | none | Pexels, same series as above |

With a Tello EDU connected (`edge-node serve --drone tello`) none of the drone clips are used:
the drone's own camera feeds the same pipeline. Every replayed flight is labelled "replay" in the
console, the trace and the report.

## Licences

- **Pexels clips** are used under the [Pexels licence](https://www.pexels.com/license/): free to
  use and modify, attribution not required. The ids above credit them anyway.
- **Clips supplied by the project owner** are used with their permission for this proposal only.
- Do not add commercial CCTV or footage downloaded from video platforms. Record where every new
  clip comes from in this file when it is added.

## Training data (not in the repository)

The aerial detector was fine-tuned on **VisDrone2019-DET** (Zhu et al., IEEE TPAMI 2021), which
`experiments/train_aerial.py` downloads into `experiments/data/` (about 2 GB, ignored by git).
VisDrone is published for research use; see `docs/models.md` for what that means for production.
