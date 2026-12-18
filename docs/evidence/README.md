# Demo evidence

Four scenarios, each run end to end through the real system on 16 December 2026: events through the ingest path, the four agents on `gemini-4-hydrogen`, policy retrieval, the approval step, the drone bridge and the console. The duty officer's answer is the only scripted part (the scenario file says what the officer approves and why). Every folder has the generated report (`report.md`, `report.json`), the workflow trace (`trace.json`, one record per node output, model call, tool call, message and decision), the terminal output and console screenshots.

| Scenario | Incident | What happened | Result |
|---|---|---|---|
| [The brief's example](assignment_example/) | INC-1043 | Camera congestion, a smoke reading and a citizen's accident report at Intersection A. Three services dispatched at 29 s; approval card at 44 s; the officer approves diversion, Level 2 escalation and the drone; its verdict starts run 2 | Multi-vehicle collision, High, 92% → 100% |
| [Secondary collision](secondary_collision/) | INC-1041, INC-1042 | A crash, then a rear-end crash in its queue 1 km south with a 997 call. Two incidents, linked as cause and consequence. The first approval launches the drone; for the second the drone is busy, and the report says so | High, 97% → 100%; High, 95%, "drone not flown" |
| [Dust storm](dust_storm/) | INC-1049 | PM10 rises to 710 µg/m³ on the Northern Ring Road and traffic slows. The model's first plan included a drone flight; the policy check sent it back (no flight at PM10 ≥ 600, KB-03 §11.1) and the second plan passed. Speed-reduction signs requested at once (KB-03 §4.3); advisory and escalation on approval | Dust storm, High, 90% |
| [Unconfirmed report](unconfirmed_report/) | INC-1048 | One citizen reports a car fire at Tahlia; the sensor reads clean air and the camera sees moving traffic. Responders are dispatched at once (a fire report is not held), the officer approves only the drone. The drone sees normal traffic; run 2 proposes a false alarm, held until the officer confirms it; then the five units alerted are stood down | Vehicle fire, High, 24% (Low) → false alarm, Low, 88% |

## Kubernetes

[`kubernetes/`](kubernetes/): the Helm chart on Docker Desktop's Kubernetes 1.36 (kind, one node), 17 December 2026.

| File | What it shows |
|---|---|
| `cluster.txt` | The release, its pods, services and volumes; the console (8080) and the broker for the edge (1884) answering through the LoadBalancers; `helm upgrade` to revision 2 (migrations: none, knowledge base: unchanged, running pods untouched) |
| `report.md`, `report.json`, `trace.json` | The brief's example on the fresh cluster (INC-1001): Multi-vehicle collision, High, 92%. "Approved, but the drone could not fly": no edge service was connected to this cluster's broker |
| `outage.txt` | The database outage drill (`tools/evidence/k8s_outage.sh`), three rounds of deleting the Postgres pod: the console is back within 5 s, the last error is logged within 3 s of the new database pod being ready, nothing restarts |
| `report_after_outage.md` | The brief's example again after the drill (INC-1002): High, 92%, policy check passed at the first attempt |
| `console.png` | The console served by the cluster, showing INC-1002 |

The first outage drill found two faults, fixed before the runs above: the pool handed out connections the restart had killed, and a reconnect sent while the database's address still pointed at the deleted pod hung for minutes (no connect timeout). See the development log, day 5.

## Files per scenario

| File | What it is |
|---|---|
| `report.md`, `report.json` | The incident report of the last run: type, severity and why, confidence and each source's contribution, evidence, actions with status and clauses, the officer's decision, every message sent (Arabic and English), supporting sources |
| `trace.json` | The audit trace of every run of the incident (INC-1043: 58 records) |
| `terminal_scenario.txt` | The scenario command and its output: status changes, the officer's decisions, the drone flight, the report |
| `*.png`, `*_panel.png` | The console at 1440×900, and the incident panel alone |

`assignment_example/` also has the operator's journey through the console (`01_start.png` to `09_assistant.png`), the agent runner's log (`terminal_agents.txt`), the edge service's log during the drone flight (`terminal_edge.txt`) and the measured timings (`timings.json`).

## How to read them

- **The drone flights are replays.** The edge's drone bridge, its limits and its detector run for real; the video is a recorded aerial clip per location (`--drone replay`), because the full live observation flight is still to come. The real lab drone has been launched from the console (take-off, live video, automatic landing): see [`live_flight/`](live_flight/). The flight log says so: `replay: intersection_responders_drone.mp4 stands in for the view at INT-A`.
- **Why High and not Critical** for the brief's example: a multi-vehicle collision is High by default (KB-02 §10.2). Critical (§10.1) needs casualties together with fire or smoke, CO at 200 ppm or more, five or more casualties, or persons trapped in a burning vehicle. The citizen reported no injuries, so the floor is High and the plan stays there (KB-02 §11.1 is this exact case).
- **Downgrades wait for a person.** New evidence may lower the estimate, but the incident keeps its classification until the duty officer confirms the reclassification (KB-05 §4.4, KB-02 §13.1; decision 006). Once confirmed, every unit alerted earlier that the new plan does not need gets a stand-down (KB-04 §8.1).
- **"Not flown".** An approved flight that could not launch (the drone was busy with INC-1041) is reported as approved but not flown, never as sent.
- **Dispatch never waits.** Life-saving dispatch goes out from fixed bilingual templates as soon as the plan passes the check (KB-02 §5.1), whatever the confidence: low confidence adds a verification request, it does not hold the ambulance (KB-02 §12.3).

## Re-running a scenario

With the stack up (`docker compose up -d`) and the edge service running (`uv run python -m edge_node serve --mqtt mqtt://localhost:1883 --drone replay --device NPU` from the repository root):

```
docker compose exec api python -m cognicity.scenario data/scenarios/unconfirmed_report.yaml --close-open --out /data/media/demo/unconfirmed_report
```

The report and trace land in `data/media/demo/<scenario>/`. Model output varies between runs; the policy check, the severity floor, the confidence fusion, dispatch and the approval rules do not.
