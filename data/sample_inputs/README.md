# Sample input data

Everything the platform needs to run a demo without real city feeds. All of it is synthetic or freely licensed.

| Path | What it is |
|---|---|
| `../scenarios/*.yaml` | Four end-to-end scenarios, replayed through the real ingest path: the brief's example (`assignment_example`), a secondary collision in the queue, a dust storm (no drone flight allowed), and an unconfirmed citizen report |
| `../videos/*.mp4` | Six traffic clips (fixed cameras and drone views) for the edge detector and the replay drone; sources and licences in `../videos/SOURCES.md` |
| `../geo/riyadh.json` | The city model: locations, cameras, sensors, facilities and pre-approved diversions |
| `../../edge/cameras/*.yaml` | Camera profiles: road zones, rule thresholds and the detector each camera uses |
| `../../knowledge_base/KB-0*.md` | The policy corpus for RAG: 5 synthetic documents, about 13 pages, 200 clauses |

## Run a scenario

From the console: open `http://localhost:8000/`, type an operator name, Scenarios tab, **Run**.

From a terminal: the scenario's scripted duty-officer decision is applied, and the report and the workflow trace land in `data/media/demo/<scenario>/` on the host:

```powershell
docker compose exec api python -m cognicity.scenario data/scenarios/assignment_example.yaml --close-open --out /data/media/demo/assignment_example
```

## Run the edge detector on a clip

```powershell
uv run python -m edge_node run --camera edge/cameras/cam-err-14-01.yaml --source data/videos/hwy_fixed_cam.mp4 --mqtt mqtt://localhost:1883
```
