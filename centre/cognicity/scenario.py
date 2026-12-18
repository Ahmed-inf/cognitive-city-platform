"""Replay a scenario through the real ingest path and collect the incident report.

    python -m cognicity.scenario data/scenarios/assignment_example.yaml
    python -m cognicity.scenario data/scenarios/assignment_example.yaml --api http://localhost:8000

Without --api, events go through cognicity.incidents.ingest_event in this process (the same
function the MQTT worker and the API call); a runner must be running to analyse them.
Times in the file are seconds relative to the last trigger event, which is stamped "now".

Writes report.md, report.json and trace.json to --out (default docs/demo/<scenario file name>);
when the scenario opens several incidents, one sub-folder per incident.
"""

import argparse
import json
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import yaml

from cognicity import drone, geo, incidents
from cognicity.agents.report import to_markdown
from contracts import FINAL_DRONE_STATES, CityEvent, GeoPoint


def build_events(sc: dict, base: datetime) -> tuple[list[CityEvent], list[CityEvent]]:
    def make(spec: dict, at_s: float, payload: dict | None = None) -> CityEvent:
        loc = geo.location(spec.get("location_id") or sc.get("location"))
        lat = spec.get("lat", loc["lat"] if loc else None)
        lon = spec.get("lon", loc["lon"] if loc else None)
        return CityEvent(
            source_type=spec["source_type"],
            source_id=spec["source_id"],
            event_type=spec["event_type"],
            timestamp=base + timedelta(seconds=at_s),
            location=GeoPoint(lat=lat, lon=lon),
            location_id=spec.get("location_id", sc.get("location") if "lat" not in spec else None),
            location_name=spec.get("location_name"),
            confidence=spec.get("confidence", 1.0),
            description=spec.get("description"),
            payload=payload if payload is not None else spec.get("payload", {}),
        )

    context = []
    for series in sc.get("context", []):
        for i, p in enumerate(series["payloads"]):
            context.append(make(series, series["from_s"] + i * series["every_s"], p))
    triggers = [make(e, e["at_s"]) for e in sc["events"]]
    return sorted(context, key=lambda e: e.timestamp), triggers


def catalogue(folder: Path) -> list[dict]:
    """Scenario files the dashboard can replay."""
    out = []
    for f in sorted(folder.glob("*.yaml")):
        sc = yaml.safe_load(f.read_text(encoding="utf-8"))
        out.append(
            {
                "id": f.stem,
                "name": sc["name"],
                "location": sc.get("location"),
                "about": sc.get("about", ""),
                "events": len(sc["events"]),
            }
        )
    return out


def inject(sc: dict, pace: float = 0.0) -> list[str | None]:
    """Send a scenario's events through the real ingest path, in this process. The duty
    officer's decision in the file is not applied: on the dashboard a person decides."""
    last = max(e["at_s"] for e in sc["events"])
    base = datetime.now(UTC) - timedelta(seconds=last if pace == 0 else 0)
    context, triggers = build_events(sc, base)
    for ev in context:
        incidents.ingest_event(ev)
    ids, t_prev = [], triggers[0].timestamp
    for ev in triggers:
        if pace:
            time.sleep(max(0.0, (ev.timestamp - t_prev).total_seconds() * pace))
            t_prev = ev.timestamp
            ev.timestamp = datetime.now(UTC)  # paced: stamped when it is actually sent
        ids.append(incidents.ingest_event(ev)[1])
    return ids


def scripted_decision(scripted: dict | list[dict], request: dict, nth: int = 0) -> dict:
    """The scenario's duty-officer decision for the nth approval request of an incident. A list
    gives one decision per request, in order (the last one repeats). `approve_kinds` approves only
    the offered actions of those kinds (the rest are rejected), as an officer who says "verify
    first" would."""
    if isinstance(scripted, list):
        scripted = scripted[min(nth, len(scripted) - 1)]
    d = {k: v for k, v in scripted.items() if k != "approve_kinds"}
    if "approve_kinds" in scripted:
        kinds = set(scripted["approve_kinds"])
        d["actions"] = [a["index"] for a in request.get("actions", []) if a["kind"] in kinds]
    return d


def main() -> None:
    ap = argparse.ArgumentParser(prog="python -m cognicity.scenario")
    ap.add_argument("file", type=Path)
    ap.add_argument("--api", help="send through the HTTP API at this URL instead of in-process")
    ap.add_argument(
        "--pace", type=float, default=0.0, help="1.0 = real time between triggers; 0 = all at once"
    )
    ap.add_argument("--out", type=Path)
    ap.add_argument("--timeout", type=float, default=900.0)
    ap.add_argument(
        "--close-open",
        action="store_true",
        help="demo/test only: close incidents left open by earlier runs, so this replay opens a new one",
    )
    args = ap.parse_args()

    sc = yaml.safe_load(args.file.read_text(encoding="utf-8"))
    last = max(e["at_s"] for e in sc["events"])
    base = datetime.now(UTC) - timedelta(seconds=last if args.pace == 0 else 0)
    context, triggers = build_events(sc, base)
    out_dir = args.out or Path("docs/demo") / args.file.stem
    http = httpx.Client(base_url=args.api, timeout=30) if args.api else None

    def send(ev: CityEvent) -> str | None:
        if http:
            r = http.post(
                "/api/events", content=ev.model_dump_json(), headers={"content-type": "application/json"}
            )
            r.raise_for_status()
            return r.json()["incident_id"]
        return incidents.ingest_event(ev)[1]

    if args.close_open:
        print(f"  closed {incidents.close_all_open()} open incidents from earlier runs")
    print(f"scenario: {sc['name']}")
    for ev in context:
        send(ev)
    print(f"  {len(context)} context events stored (traffic counts, sensor readings)")
    t_prev, ids = triggers[0].timestamp, []
    for ev in triggers:
        if args.pace:
            time.sleep(max(0.0, (ev.timestamp - t_prev).total_seconds() * args.pace))
            t_prev = ev.timestamp
        iid = send(ev)
        ids.append(iid)
        print(f"  {ev.event_type:<18} {ev.source_type}:{ev.source_id:<16} -> {iid}")
    # a scenario may open more than one incident (a crash and the secondary crash in its queue):
    # follow each, give each the scripted decision, and save each report
    order = list(dict.fromkeys(i for i in ids if i))
    expected = {iid: {ev.event_id for ev, i in zip(triggers, ids, strict=True) if i == iid} for iid in order}
    if len(order) > 1:
        print(f"  note: events went to {len(order)} incidents: {order}")

    def get(path: str, iid: str) -> dict | list:
        if http:
            r = http.get(path)
            r.raise_for_status()
            return r.json()
        if path.endswith("/trace"):
            return json.loads(json.dumps(incidents.get_trace(iid), default=str))
        return json.loads(json.dumps(incidents.detail(iid), default=str))

    def mission(mission_id: str) -> dict:
        if http:
            missions = http.get("/api/drone").json().get("missions") or []
            return next((m for m in missions if m["mission_id"] == mission_id), {})
        return json.loads(json.dumps(drone.get_mission(mission_id), default=str))

    baseline = {iid: get(f"/api/incidents/{iid}", iid)["current_run"] for iid in order}
    deadline, t0 = time.time() + args.timeout, time.time()
    decided: set[tuple[str, int]] = set()
    flights: dict[str, str] = {}  # incident -> the flight its approval launched
    last_status: dict[str, str] = {}
    done: dict[str, dict] = {}
    while len(done) < len(order):
        if time.time() > deadline:
            waiting = {i: last_status.get(i) for i in order if i not in done}
            sys.exit(f"timed out waiting for {waiting}")
        for iid in order:
            if iid in done:
                continue
            inc = get(f"/api/incidents/{iid}", iid)
            if inc["status"] != last_status.get(iid):
                print(f"  [{time.time() - t0:5.0f} s] {iid} {inc['status']}")
                last_status[iid] = inc["status"]
            if (
                inc["status"] == "awaiting_approval"
                and inc["current_run"] > baseline[iid]
                and (iid, inc["current_run"]) not in decided
                and sc.get("decision")
            ):
                nth = sum(1 for i, _ in decided if i == iid)
                d = scripted_decision(sc["decision"], inc.get("approval") or {}, nth)
                approved = (
                    "all"
                    if d.get("actions") is None
                    else ", ".join(
                        a["kind"]
                        for a in (inc.get("approval") or {}).get("actions", [])
                        if a["index"] in d["actions"]
                    )
                    or "nothing"
                )
                print(f"  duty officer ({d['officer']}) on {iid}: {d['decision']} ({approved})")
                if http:
                    r = http.post(f"/api/incidents/{iid}/decision", json=d)
                    r.raise_for_status()
                    flight = r.json().get("flight")
                else:
                    flight = drone.record_decision({**inc, "incident_id": iid}, d)[1]
                if flight and flight.get("mission_id"):
                    flights[iid] = flight["mission_id"]
                    print(
                        f"  drone flight {flight['mission_id']} launched for {iid} (the approval confirms it)"
                    )
                elif flight:
                    print(f"  drone not launched for {iid}: {flight.get('error')}")
                decided.add((iid, inc["current_run"]))
            covered = {e["event_id"] for e in (inc["report"] or {}).get("evidence", [])}
            finished = inc["status"] == "active" and inc["report"]["run"] == inc["current_run"]
            if finished and iid in flights:  # also wait for the verdict and the re-analysis it starts
                m = mission(flights[iid])
                state, verdict = m.get("state"), m.get("verdict_event_id")
                if state != last_status.get(flights[iid]):
                    print(f"  [{time.time() - t0:5.0f} s] {flights[iid]} {state}")
                    last_status[flights[iid]] = state
                finished = state in FINAL_DRONE_STATES and (not verdict or verdict in covered)
            if finished and expected[iid] <= covered:
                done[iid] = inc
        time.sleep(1)

    for iid in order:
        report = done[iid]["report"]
        target = out_dir if len(order) == 1 else out_dir / iid
        target.mkdir(parents=True, exist_ok=True)
        md = to_markdown(report)
        (target / "report.md").write_text(md, encoding="utf-8")
        (target / "report.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        trace = get(f"/api/incidents/{iid}/trace", iid)
        (target / "trace.json").write_text(json.dumps(trace, indent=2, ensure_ascii=False), encoding="utf-8")
        print(
            f"\n{md}\n\nsaved to {target}/ (report.md, report.json, trace.json: {len(trace)} trace records)"
        )


if __name__ == "__main__":
    main()
