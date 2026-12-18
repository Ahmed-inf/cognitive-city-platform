# Demo

## `cognicity_demo.mp4`: the brief's example, recorded live (3 min 37 s)

The console at 1600×1000 while the brief's example runs end to end through the real system: the
three alerts, the four agents, the approval card, the drone flight (replay mode, a recorded aerial
clip), run 2 with the drone's verdict, the evidence, plan and audit trace, and the operator
assistant. It is real time, not sped up: the waits are the agents' actual model time. Captions
explain each step, so it plays without a voice-over. The duty officer's "Approve all" is clicked
by the recording script; everything else is the platform.

It is the backup for the live demo. To record it again, with the stack and the edge service running:

```
cd tools/evidence
$env:FFMPEG = (uv run --package edge-node python -c "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())")
node capture.mjs video
```

The script resets the demo, drives the installed Microsoft Edge (Playwright), records the page at
10 frames per second from the browser's screencast and encodes H.264 with ffmpeg.

## Live demo, about 3 minutes

1. **The problem** (slide 3): four sources that rarely meet; authority must stay with people.
2. **Run the brief's example** in the console (Scenarios → Run). While the agents work, open the
   design package at slide 9 (the graph) and say what each agent is doing.
3. **The approval card** (under a minute in): dispatch already sent; diversion, escalation and the drone
   wait for you. Approve.
4. **The drone** (Drone tab): its video through the same detector; its verdict starts run 2.
5. **Why to trust it**: Evidence tab (confidence from the evidence), Plan tab (a clause for every
   action), Audit trace (every call and decision).
6. **Edge**: upload `data/videos/hwy_fixed_cam.mp4` (Video upload): processed on the NPU at about
   33 frames per second.

If the network or the model API fails, play `cognicity_demo.mp4` instead.

## `assignment_example/`

The scenario command's default output (`python -m cognicity.scenario`) from day 2 (INC-1002),
kept because the development log refers to it. The current evidence is in `docs/evidence/`.
