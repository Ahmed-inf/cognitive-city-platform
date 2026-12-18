# 008. The drone: observe only, launched by a person, safety limits enforced at the edge

**Status:** accepted (day 3)

## Context
"Physical AI" means the system acts in the physical world. Here it can send a drone to look at an incident, the cheapest way to confirm or contradict an ambiguous report. Flying over a city is regulated (GACA), affects privacy, and must never depend on a language model's judgement or a network link to stay safe.

## Decision
- **Agents may recommend a flight and prepare the mission; only a person launches it** (KB-03 §10.5). In the console, approving the drone action is the flight confirmation.
- **Safety limits are code on the edge box that controls the drone**, not prompts: flight time limit and automatic landing, operator "land now", weather and visibility limits (no flight in a dust event, KB-03 §11.1), observe-only. A lost link lands the drone; the centre cannot override these limits.
- **The drone's video goes through the same edge pipeline** as fixed cameras, with the aerial model (009). After at least 10 s over the scene and 2 s of continuous tracking it sends one verdict (KB-03 §12), which states only what is visible (§12.4).
- The verdict is new evidence: the incident is re-analysed, confidence updated, decisions already made carried over.
- Every flight has a record: mission, incident, operator, times, outcome (KB-03 §15).

## Hardware: a lab unit now, an approved drone in the city
- **The Ryze Tello EDU is the lab unit, not the city's drone.** It is small, safe to fly indoors and has an open SDK, so the workflow can be shown in a room (KB-03 §9.3).
- **In the city the bridge drives a docked drone of an approved type**, for example a DJI Matrice 3D in a DJI Dock 2. It is registered with GACA and flown under GACA's operating permit by a certified remote pilot, with any approvals other government agencies require. A docked drone because DJI's Cloud API flies an aircraft from a control room only through a dock; a hand-flown drone such as a Mavic 3 Enterprise on its remote controller reports telemetry and video, but its pilot flies it.
- **Only the driver changes.** The bridge and its limits use the `Driver` interface in `edge/edge_node/drone.py` (connect, battery, take off, arrive, hold, video, land). The bridge adds an "en route" phase for drones that fly to the scene, with the same safety checks, and starts their video on arrival.
- **The DJI driver** (`edge/edge_node/dji_dock.py`) speaks DJI Cloud API over MQTT: the dock is bound to the platform's broker, and the driver sends `flight_authority_grab`, `takeoff_to_point`, `live_start_push` and `return_home`. Before take-off it refuses when the aircraft is not in the dock, when the dock's weather station reports wind above 30 km/h or rain (KB-03 §11.1), or when the scene is outside the permitted radius. It flies to a point 50 m short of the scene, on the dock's side, at 60 m (§10.2, §11.3); "land" means return to the dock (§11.2, §11.5). **It has not flown**: there is no DJI hardware here, so it is written to DJI's published protocol and tested against a simulated dock. Its first runs use DJI's simulated mission (`--dji-simulate`), in which the aircraft stays in the dock.
- A replay mode streams recorded aerial footage through the same code path when no drone can fly; the console labels it "REPLAY".

## Alternatives considered
| Option | Why not |
|---|---|
| Autonomous launch by the agents | Against KB-03 §10.5 and aviation practice |
| Limits enforced in the centre | A network failure would leave the drone without them |

## Evidence
`docs/evidence/live_flight/` (the real lab drone launched from the console); `docs/evidence/assignment_example/05_drone_flight.png`; `edge/edge_node/drone.py`, `edge/tests/test_drone.py`; `edge/edge_node/dji_dock.py`, `edge/tests/test_dji_dock.py` (DJI dock, simulated only).
