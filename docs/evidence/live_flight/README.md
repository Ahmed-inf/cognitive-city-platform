# Live flight: the lab drone, launched from the console

**18 December 2026, 00:17 Riyadh time, indoors, with the Tello EDU lab unit.** The duty officer
pressed **Fly again** on INC-1053 in the console. The centre sent the verification command over
MQTT, and the edge's drone bridge flew the real drone (`serve --drone tello`, the Tello's SDK over
UDP). Nothing in this run is simulated or replayed.

| Riyadh time | State | What happened |
|---|---|---|
| 00:17:41 | `connecting` | SDK mode; battery read from the drone: 70 % (take-off needs 35 %) |
| 00:17:42 | `taking_off` | first frame of the drone's live video received (no take-off without a picture), then take-off |
| 00:17:47 | `landing` | at 80 cm (the drone's time-of-flight sensor) the drone refused the climb with `error No valid imu`; the bridge landed it at once |
| 00:17:51 | `idle` | back on the floor, 65 %, ready |

- [`timeline.json`](timeline.json): every status the console received, as recorded from its API.
- [`edge_log.txt`](edge_log.txt): the edge service's log for the flight.

## What it shows

The whole chain is real hardware and real software: the operator's confirmation in the console,
the MQTT command, the edge bridge, the drone's own battery and height readings, its live camera,
and the bridge's rule that any error in the air ends in a landing. The refusal was handled exactly
as designed: the drone was on the floor four seconds later.

## What it found, and what changed

Flying the real drone found two things no test against a fake drone could:

1. **The Tello answers only the port that first sent it `command`** after it is switched on. A
   wake-up sent from another program left the edge with a dead link until the drone was restarted.
   The edge now wakes the drone itself from its own port (`TelloDriver` in
   `edge/edge_node/drone.py`).
2. **`No valid imu`** means the drone cannot hold its position: its downward camera needs a
   textured, well-lit floor. The bridge now hovers 2 s after take-off before it climbs, and the
   pre-flight checklist asks for bright light and a patterned floor.

## What is still to come

A full 60 s observation with the detector running on the live drone video. The complete
verification flights in the scenario evidence use recorded aerial clips through the same bridge
(`--drone replay`, labelled "replay" everywhere). The drone's live video itself was tested on the
ground through the same driver on 17 December: first frame in about 2 s, 960×720.

The Tello EDU is only the lab unit. The city would fly an approved docked drone, registered with
GACA; its DJI driver is written to DJI's published protocol and tested against a simulated dock,
and has not flown.
