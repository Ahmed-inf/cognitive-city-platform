import { useCallback, useEffect, useRef, useState } from "react";
import { api, type Alert, type City, type Drone, type IncidentDetail as Detail, type IncidentRow, type Mission, type TraceRow, type UploadJob } from "./api";
import { ChatPanel } from "./components/ChatPanel";
import { CityMap } from "./components/CityMap";
import { IncidentDetail } from "./components/IncidentDetail";
import { IncidentList } from "./components/IncidentList";
import { OpsPanel, type OpsTab } from "./components/OpsPanel";
import { useLive, type LiveMessage } from "./live";

function useDebounced() {
  const timers = useRef<Record<string, number>>({});
  return useCallback((key: string, fn: () => void, ms = 300) => {
    window.clearTimeout(timers.current[key]);
    timers.current[key] = window.setTimeout(fn, ms);
  }, []);
}

export default function App() {
  const [city, setCity] = useState<City | null>(null);
  const [incidents, setIncidents] = useState<IncidentRow[]>([]);
  const [events, setEvents] = useState<Alert[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [detail, setDetail] = useState<Detail | null>(null);
  const [trace, setTrace] = useState<TraceRow[]>([]);
  const [drones, setDrones] = useState<Drone[]>([]);
  const [missions, setMissions] = useState<Mission[]>([]);
  const [jobs, setJobs] = useState<UploadJob[]>([]);
  const [chatOpen, setChatOpen] = useState(false);
  const [opsTab, setOpsTab] = useState<OpsTab>("drone");
  const [operator, setOperator] = useState(() => localStorage.getItem("operator") || "Duty officer");
  const [clock, setClock] = useState(new Date());
  const later = useDebounced();
  const sel = useRef<string | null>(null);
  sel.current = selected;

  const loadIncidents = useCallback(() => api.incidents().then(setIncidents).catch(() => {}), []);
  const loadEvents = useCallback(() => api.alerts().then(setEvents).catch(() => {}), []);
  const loadDrone = useCallback(
    () =>
      api
        .drone()
        .then((d) => {
          setDrones(d.drones);
          setMissions(d.missions);
        })
        .catch(() => {}),
    [],
  );
  const loadJobs = useCallback(() => api.uploads().then(setJobs).catch(() => {}), []);
  const loadSelected = useCallback(() => {
    const id = sel.current;
    if (!id) return;
    api.incident(id).then((d) => sel.current === id && setDetail(d)).catch(() => {});
    api.trace(id).then((t) => sel.current === id && setTrace(t)).catch(() => {});
  }, []);

  const onLive = useCallback(
    (m: LiveMessage) => {
      switch (m.kind) {
        case "resync":
          loadIncidents();
          loadEvents();
          loadDrone();
          loadJobs();
          loadSelected();
          break;
        case "event":
          if (m.is_trigger) later("events", loadEvents, 400);
          break;
        case "incident":
          later("incidents", loadIncidents, 300);
          later("events", loadEvents, 400); // alerts show their incident and its status
          if (m.incident_id === sel.current) later("selected", loadSelected, 300);
          break;
        case "trace":
          if (m.incident_id === sel.current) later("selected", loadSelected, 500);
          break;
        case "drone":
        case "mission":
          later("drone", loadDrone, 150);
          break;
        case "job":
          if (m.job) setJobs((js) => [m.job as UploadJob, ...js.filter((j) => j.job_id !== m.job.job_id)].slice(0, 20));
          else later("jobs", loadJobs, 300);
          break;
      }
    },
    [later, loadIncidents, loadEvents, loadDrone, loadJobs, loadSelected],
  );
  const connected = useLive(onLive);

  useEffect(() => {
    api.city().then(setCity);
    const t = window.setInterval(() => setClock(new Date()), 1000);
    return () => window.clearInterval(t);
  }, []);
  useEffect(() => {
    setDetail(null);
    setTrace([]);
    loadSelected();
  }, [selected, loadSelected]);
  useEffect(() => {
    localStorage.setItem("operator", operator);
  }, [operator]);
  // open the newest incident that waits for approval, if nothing is selected
  useEffect(() => {
    if (!selected) {
      const first = incidents.find((i) => i.status === "awaiting_approval") ?? incidents.find((i) => ["new", "analysing", "resuming", "active"].includes(i.status));
      if (first) setSelected(first.incident_id);
    }
  }, [incidents, selected]);

  const drone = drones[0] ?? null;
  const active = missions.find((m) => !["landed", "aborted", "failed"].includes(m.state)) ?? null;
  const waiting = incidents.filter((i) => i.status === "awaiting_approval").length;

  return (
    <div className="h-full flex flex-col">
      <header className="flex items-center gap-4 px-4 h-11 border-b border-ink-800 bg-ink-900 shrink-0">
        <div className="flex items-center gap-2">
          <div className="w-5 h-5 rounded bg-teal-700 grid place-items-center text-[10px] font-bold">CC</div>
          <span className="font-semibold">Riyadh Cognitive City</span>
          <span className="text-ink-400">Operations console</span>
        </div>
        {waiting ? <span className="mono text-[11px] text-amber-400 blink">{waiting} awaiting approval</span> : null}
        <div className="ml-auto flex items-center gap-3">
          <label className="flex items-center gap-1.5 text-[11.5px] text-ink-400">
            Operator
            <input className="input w-36" value={operator} onChange={(e) => setOperator(e.target.value)} />
          </label>
          <button className={`btn ${chatOpen ? "btn-primary" : ""}`} onClick={() => setChatOpen(!chatOpen)}>
            Assistant
          </button>
          <span className={`mono text-[11px] ${connected ? "text-emerald-400" : "text-sev-critical"}`}>{connected ? "● live" : "● reconnecting"}</span>
          <span className="mono text-[11px] text-ink-300">{clock.toLocaleTimeString()}</span>
        </div>
      </header>
      <main className="flex-1 min-h-0 grid grid-cols-[minmax(230px,320px)_minmax(0,1fr)_minmax(330px,480px)] gap-2 p-2">
        <IncidentList incidents={incidents} events={events} selected={selected} onSelect={setSelected} onScenarios={() => setOpsTab("scenarios")} />
        <div className="grid grid-rows-[1fr_minmax(250px,36%)] gap-2 min-h-0">
          <div className="panel relative overflow-hidden">
            <CityMap city={city} incidents={incidents} selected={selected} onSelect={setSelected} mission={active} />
            <Legend />
          </div>
          <OpsPanel tab={opsTab} onTab={setOpsTab} drone={drone} missions={missions} jobs={jobs} operator={operator} onSelect={setSelected} />
        </div>
        <div className="relative min-h-0">
          {detail ? (
            <IncidentDetail inc={detail} trace={trace} operator={operator} drone={drone} missions={missions} />
          ) : (
            <Welcome
              open={incidents.filter((i) => ["new", "analysing", "awaiting_approval", "resuming", "active"].includes(i.status)).length}
              drone={drone}
              onScenarios={() => setOpsTab("scenarios")}
              onUpload={() => setOpsTab("uploads")}
            />
          )}
          {chatOpen ? (
            <div className="absolute inset-x-0 bottom-0 h-[70%] z-10">
              <ChatPanel incidentId={selected} operator={operator} onClose={() => setChatOpen(false)} />
            </div>
          ) : null}
        </div>
      </main>
    </div>
  );
}

function Legend() {
  const item = (el: JSX.Element, text: string) => (
    <span className="flex items-center gap-1">
      {el}
      {text}
    </span>
  );
  return (
    <div className="absolute left-2 top-2 z-[1] flex flex-wrap gap-x-3 gap-y-1 rounded bg-ink-900/85 border border-ink-800 px-2 py-1 text-[10.5px] text-ink-300 max-w-[75%]">
      {item(<span className="w-2 h-2 bg-sky-400 rounded-[2px] inline-block" />, "camera")}
      {item(<span className="w-2 h-2 bg-lime-400 rounded-full inline-block" />, "air sensor")}
      {item(<span className="mono text-[9px] border border-ink-600 rounded px-0.5">H F P</span>, "hospital · civil defense · police")}
      {item(<span className="w-2.5 h-2.5 rounded-full inline-block" style={{ background: "#e8590c" }} />, "incident (colour = severity)")}
      {item(<span className="w-2.5 h-2.5 rounded-sm inline-block bg-drone" />, "drone in flight")}
    </div>
  );
}

function Welcome({ open, drone, onScenarios, onUpload }: { open: number; drone: Drone | null; onScenarios: () => void; onUpload: () => void }) {
  return (
    <div className="panel h-full flex flex-col justify-center px-6 text-[12.5px] text-ink-300 gap-3">
      <div className="text-ink-100 font-semibold text-[14px]">{open ? `${open} open incident${open > 1 ? "s" : ""}: pick one on the left or on the map` : "No open incidents"}</div>
      <div>Incidents open by themselves when cameras, sensors, 911 calls or citizen reports describe the same place within 15 minutes. The agents assess each one; you approve what needs a person.</div>
      <div className="space-y-1.5">
        <button className="btn w-full justify-start" onClick={onScenarios}>
          Replay a scenario (the brief's example and three more)
        </button>
        <button className="btn w-full justify-start" onClick={onUpload}>
          Upload a traffic video for the edge detector
        </button>
      </div>
      <div className="mono text-[11px] text-ink-400">
        Drone: {drone ? `${drone.drone_id} · ${drone.state}${drone.status.mode === "replay" ? " (replay)" : ""}` : "not connected"}
      </div>
    </div>
  );
}
