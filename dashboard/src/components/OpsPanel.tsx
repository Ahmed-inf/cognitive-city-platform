import { useEffect, useRef, useState } from "react";
import { api, label, time, type City, type Drone, type Mission, type UploadJob } from "../api";
import { ErrorLine, Tabs } from "./Common";

export type OpsTab = "drone" | "uploads" | "scenarios";

export function OpsPanel({
  tab,
  onTab: setTab,
  drone,
  missions,
  jobs,
  operator,
  onSelect,
}: {
  tab: OpsTab;
  onTab: (t: OpsTab) => void;
  drone: Drone | null;
  missions: Mission[];
  jobs: UploadJob[];
  operator: string;
  onSelect: (id: string) => void;
}) {
  const active = missions.find((m) => !["landed", "aborted", "failed"].includes(m.state)) ?? null;
  const running = jobs.filter((j) => j.state === "running" || j.state === "queued").length;
  useEffect(() => {
    if (active) setTab("drone");
  }, [active?.mission_id]); // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <div className="panel flex flex-col min-h-0 h-full">
      <Tabs
        tabs={[
          { id: "drone", label: "Drone", badge: active ? "in flight" : undefined, warn: !!active },
          { id: "uploads", label: "Video upload", badge: running || undefined },
          { id: "scenarios", label: "Scenarios" },
        ]}
        value={tab}
        onChange={setTab}
      />
      {/* keyed by tab: each tab opens at its top, not at the previous tab's scroll position */}
      <div key={tab} className="flex-1 min-h-0 overflow-y-auto">
        {tab === "drone" && <DroneTab drone={drone} missions={missions} active={active} operator={operator} onSelect={onSelect} />}
        {tab === "uploads" && <UploadTab jobs={jobs} operator={operator} />}
        {tab === "scenarios" && <ScenarioTab />}
      </div>
    </div>
  );
}

function Feed({ url, label: tag }: { url: string | undefined; label?: string }) {
  const [broken, setBroken] = useState(false);
  useEffect(() => {
    setBroken(false);
  }, [url]);
  if (!url || broken)
    return (
      <div className="aspect-video bg-ink-950 rounded border border-ink-800 grid place-items-center text-ink-400 text-[12px]">
        {url ? "feed not reachable (edge service on this PC?)" : "no live feed"}
      </div>
    );
  return (
    <div className="relative">
      <img src={url} onError={() => setBroken(true)} className="w-full aspect-video object-contain bg-black rounded border border-ink-800" />
      {tag ? <span className="absolute top-1.5 left-1.5 mono text-[10.5px] bg-black/70 px-1.5 rounded text-drone">{tag}</span> : null}
    </div>
  );
}

function DroneTab({
  drone,
  missions,
  active,
  operator,
  onSelect,
}: {
  drone: Drone | null;
  missions: Mission[];
  active: Mission | null;
  operator: string;
  onSelect: (id: string) => void;
}) {
  const [error, setError] = useState<string | null>(null);
  const land = async () => {
    setError(null);
    try {
      await api.land(operator);
    } catch (e) {
      setError(String((e as Error).message));
    }
  };
  const st = active?.status ?? {};
  const replay = (active?.mode ?? drone?.status.mode) === "replay";
  const indoor = replay || !st.aircraft || st.aircraft === "Tello EDU"; // the 60 s limit is the indoor unit's
  return (
    <div className="grid grid-cols-[1.25fr_1fr] gap-3 p-3">
      <div>
        <Feed url={active ? st.feed_url : undefined} label={active ? (replay ? "REPLAY · recorded clip" : `LIVE · ${st.aircraft ?? "drone"}`) : undefined} />
        <div className="flex items-center gap-2 mt-2">
          <button className={`btn ${active ? "btn-danger" : ""}`} onClick={land} disabled={!active} title="KB-03 §11.4: lands now (a docked drone returns to its dock)">
            {active ? "LAND NOW" : "Land"}
          </button>
          <span className="mono text-[11px] text-ink-400">
            {drone ? `${drone.drone_id} · ${label(drone.state)}` : "no drone"}
            {drone?.status.battery != null ? ` · battery ${drone.status.battery}%` : ""}
            {replay ? " · replay" : ""}
          </span>
        </div>
        <ErrorLine error={error} />
      </div>
      <div className="min-w-0">
        {active ? (
          <div className="text-[12px] space-y-0.5 mb-2">
            <div>
              <span className="mono text-drone">{active.mission_id}</span>{" "}
              <button className="mono text-accent hover:underline" onClick={() => active.incident_id && onSelect(active.incident_id)}>
                {active.incident_id}
              </button>{" "}
              · {label(active.state)}
            </div>
            <div className="mono text-[11px] text-ink-400">
              {st.flight_s != null ? `${st.flight_s}s${indoor ? " / 60s" : ""}` : ""} {st.height_cm != null ? `· ${height(st.height_cm)}` : ""}
              {st.battery != null ? ` · ${st.battery}%` : ""}
            </div>
            <div className="text-ink-300">{st.message}</div>
          </div>
        ) : (
          <div className="text-[11.5px] text-ink-400 mb-2">
            The drone flies only when an operator confirms it: approve its action on an incident, or press <b>Request drone</b>. It rises, streams through the
            same detector for up to 60 s, sends one verdict after 10 s of observation, and lands (KB-03 §11.4, §12).
          </div>
        )}
        <div className="label mb-1">Flight records (KB-03 §15.1)</div>
        <div className="space-y-1">
          {missions.slice(0, 6).map((m) => (
            <div key={m.mission_id} className="text-[11.5px] border-b border-ink-800/60 pb-1">
              <span className="mono text-ink-300">{m.mission_id}</span> <span className="mono text-ink-400">{m.incident_id}</span>{" "}
              <span className={m.state === "landed" ? "text-emerald-400" : m.state === "failed" || m.state === "aborted" ? "text-sev-high" : "text-drone"}>
                {label(m.state)}
              </span>{" "}
              {m.verdict_event_id ? <span className="text-ink-400">· verdict sent </span> : null}
              <span className="text-ink-400">
                {m.mode ?? ""} · {m.requested_by} · {time(m.requested_at)}
              </span>
              {m.abort_reason ? <div className="text-ink-400">{m.abort_reason}</div> : null}
            </div>
          ))}
          {!missions.length ? <div className="text-ink-400 text-[11.5px]">none yet</div> : null}
        </div>
      </div>
    </div>
  );
}

function UploadTab({ jobs, operator }: { jobs: UploadJob[]; operator: string }) {
  const [profiles, setProfiles] = useState<City["cameras"]>([]);
  const [camera, setCamera] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const file = useRef<HTMLInputElement>(null);
  const [chosen, setChosen] = useState<string>("");
  useEffect(() => {
    api.profiles().then((p) => {
      setProfiles(p);
      setCamera((c) => c || p[0]?.id || "");
    });
  }, []);
  const send = async () => {
    const f = file.current?.files?.[0];
    if (!f) return setError("choose a video file");
    setBusy(true);
    setError(null);
    try {
      await api.upload(f, camera, operator);
      if (file.current) file.current.value = "";
      setChosen("");
    } catch (e) {
      setError(String((e as Error).message));
    } finally {
      setBusy(false);
    }
  };
  const current = jobs.find((j) => j.state === "running") ?? jobs[0];
  return (
    <div className="grid grid-cols-[1.25fr_1fr] gap-3 p-3">
      <div>
        {current && current.state === "running" ? (
          <Feed url={current.status.feed_url} label={`${current.job_id} · ${Math.round(current.progress * 100)}%`} />
        ) : current?.status.clip_uri ? (
          <div>
            <video src={`/media/${current.status.clip_uri}`} controls className="w-full aspect-video bg-black rounded border border-ink-800" />
            <div className="mono text-[10.5px] text-ink-400 mt-1">
              {current.job_id} · {current.file_name} · annotated by the edge detector
            </div>
          </div>
        ) : (
          <Feed url={undefined} />
        )}
      </div>
      <div className="min-w-0">
        <div className="text-[11.5px] text-ink-400 mb-2">
          The clip runs through the edge pipeline (YOLO on the NPU, tracker, incident rules) as if it came from the chosen camera; its events reach the agents like
          live camera events.
        </div>
        <input ref={file} type="file" accept="video/*" className="hidden" onChange={(e) => setChosen(e.target.files?.[0]?.name ?? "")} />
        <div className="flex items-center gap-2">
          <button className="btn" onClick={() => file.current?.click()}>
            Choose video…
          </button>
          <span className="text-[11.5px] text-ink-400 truncate">{chosen || "mp4, mov, avi, mkv or webm, up to 500 MB"}</span>
        </div>
        <div className="flex gap-2 mt-2">
          <select className="input flex-1 min-w-0" value={camera} onChange={(e) => setCamera(e.target.value)}>
            {profiles.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name} ({p.location})
              </option>
            ))}
          </select>
          <button className="btn btn-primary" disabled={busy || !camera || !chosen} onClick={send}>
            {busy ? "Uploading…" : "Upload"}
          </button>
        </div>
        <ErrorLine error={error} />
        <div className="label mt-3 mb-1">Recent uploads</div>
        {jobs.slice(0, 5).map((j) => (
          <div key={j.job_id} className="text-[11.5px] border-b border-ink-800/60 pb-1 mb-1">
            <span className="mono text-ink-300">{j.job_id}</span> {j.file_name}{" "}
            <span className={j.state === "done" ? "text-emerald-400" : j.state === "failed" ? "text-sev-critical" : "text-accent"}>
              {j.state}
              {j.state === "running" ? ` ${Math.round(j.progress * 100)}%` : ""}
            </span>
            <div className="text-ink-400">
              {j.camera_id}
              {j.status.summary ? ` · ${j.status.summary.events?.length ?? 0} events · ${j.status.summary.pipeline_fps} fps on ${j.status.summary.device}` : ""}
              {j.status.error ? ` · ${j.status.error}` : ""}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function ScenarioTab() {
  const [list, setList] = useState<Awaited<ReturnType<typeof api.scenarios>>>([]);
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [paced, setPaced] = useState(false);
  useEffect(() => {
    api.scenarios().then(setList).catch((e) => setError(String(e.message)));
  }, []);
  const run = async (id: string) => {
    setError(null);
    try {
      const r = await api.runScenario(id, paced ? 0.25 : 0);
      setMsg(`${r.events} alerts sent${paced ? " (paced, over about a minute)" : ""}: the incident opens on the left and the agents start.`);
    } catch (e) {
      setError(String((e as Error).message));
    }
  };
  const reset = async () => {
    if (!window.confirm("Archive all open incidents? (demo only; in operation a person closes each incident)")) return;
    try {
      const r = await api.reset();
      setMsg(`${r.archived} incident(s) archived`);
    } catch (e) {
      setError(String((e as Error).message));
    }
  };
  return (
    <div className="p-3">
      <div className="flex items-center gap-3 mb-2">
        <span className="text-[11.5px] text-ink-400">Scripted alerts go through the real ingest path; the approval is yours.</span>
        <label className="ml-auto text-[11.5px] flex items-center gap-1">
          <input type="checkbox" checked={paced} onChange={(e) => setPaced(e.target.checked)} className="accent-teal-500" /> paced (real timing, slower)
        </label>
        <button className="btn" onClick={reset}>
          Reset demo
        </button>
      </div>
      <div className="grid grid-cols-2 gap-2">
        {list.map((s) => (
          <div key={s.id} className="rounded border border-ink-800 p-2">
            <div className="font-medium text-[12.5px]">{s.name}</div>
            <div className="text-[11.5px] text-ink-400 mt-0.5">{s.about}</div>
            <div className="flex items-center mt-1.5">
              <span className="mono text-[10.5px] text-ink-400">
                {s.location} · {s.events} alerts
              </span>
              <button className="btn btn-primary ml-auto" onClick={() => run(s.id)}>
                Run
              </button>
            </div>
          </div>
        ))}
      </div>
      {msg ? <div className="text-[12px] text-accent mt-2">{msg}</div> : null}
      <ErrorLine error={error} />
    </div>
  );
}

const height = (cm: number) => (cm >= 1000 ? `${Math.round(cm / 100)} m` : `${cm} cm`);
