import { useState } from "react";
import { ago, label, type Alert, type IncidentRow } from "../api";
import { SevChip, StatusChip, Tabs } from "./Common";

export const OPEN = new Set(["new", "analysing", "awaiting_approval", "resuming", "active"]);
const SOURCE_ICON: Record<string, string> = { camera: "CAM", sensor: "ENV", citizen: "CIT", dispatch: "911", drone: "UAV" };

export function IncidentList({
  incidents,
  events,
  selected,
  onSelect,
  onScenarios,
}: {
  incidents: IncidentRow[];
  events: Alert[];
  selected: string | null;
  onSelect: (id: string) => void;
  onScenarios: () => void;
}) {
  const [tab, setTab] = useState<"open" | "all" | "alerts">("open");
  const open = incidents.filter((i) => OPEN.has(i.status));
  const waiting = open.filter((i) => i.status === "awaiting_approval").length;
  const rows = tab === "open" ? open : incidents.filter((i) => i.status !== "archived");
  const lastHour = events.filter((e) => Date.now() - new Date(e.timestamp).getTime() < 3600_000).length;
  return (
    <div className="panel flex flex-col min-h-0 h-full">
      <Tabs
        tabs={[
          { id: "open", label: "Open", badge: waiting ? `${waiting} to approve` : open.length || undefined, warn: waiting > 0 },
          { id: "all", label: "All" },
          { id: "alerts", label: "Alerts", badge: lastHour ? `${lastHour} in 1 h` : undefined },
        ]}
        value={tab}
        onChange={setTab}
      />
      <div className="overflow-y-auto flex-1">
        {tab === "alerts" ? (
          events.length === 0 ? (
            <div className="p-4 text-ink-400 text-[12px]">No alerts. Cameras, sensors, 911 and citizen reports appear here as they arrive.</div>
          ) : (
            events.map((e) => (
              <button
                key={e.event_id}
                onClick={() => e.incident_id && onSelect(e.incident_id)}
                className={`w-full text-left px-3 py-2 border-b border-ink-800/70 ${e.incident_id ? "hover:bg-ink-850" : "cursor-default"}`}
              >
                <div className="flex items-center gap-2">
                  <span className="mono text-[10px] text-ink-400 w-7">{SOURCE_ICON[e.source_type] ?? e.source_type}</span>
                  <span className="font-medium">{label(e.event_type)}</span>
                  <span className="ml-auto mono text-ink-400 text-[10.5px]">{ago(e.timestamp)}</span>
                </div>
                <div className="text-ink-300 text-[12px] mt-0.5 line-clamp-2 pl-9">{e.description}</div>
                <div className="mono text-[10.5px] text-ink-400 pl-9">
                  {e.source_id} · {e.location_id ?? e.location_name}
                  {e.incident_id ? (
                    <>
                      {" · "}
                      <span className="text-accent">{e.incident_id}</span> {e.incident_status ? label(e.incident_status) : ""}
                    </>
                  ) : null}
                </div>
              </button>
            ))
          )
        ) : rows.length === 0 ? (
          <div className="p-4 text-ink-400 text-[12px] space-y-2">
            <div>No {tab === "open" ? "open " : ""}incidents.</div>
            <button className="btn" onClick={onScenarios}>
              Replay a scenario
            </button>
          </div>
        ) : (
          rows.map((i) => (
            <button
              key={i.incident_id}
              onClick={() => onSelect(i.incident_id)}
              className={`w-full text-left px-3 py-2.5 border-b border-ink-800/70 hover:bg-ink-850 ${
                selected === i.incident_id ? "bg-ink-850 border-l-2 border-l-accent" : ""
              }`}
            >
              <div className="flex items-center gap-2">
                <span className="mono text-ink-300">{i.incident_id}</span>
                <SevChip sev={i.severity} />
                <span className="ml-auto">
                  <StatusChip status={i.status} />
                </span>
              </div>
              <div className="mt-1 font-medium capitalize">{i.incident_type ? label(i.incident_type) : "Assessing…"}</div>
              <div className="flex items-center gap-2 text-[11.5px] text-ink-400 mt-0.5">
                <span className="truncate">{i.location_name ?? i.location_id}</span>
                <span className="ml-auto mono whitespace-nowrap">
                  {i.confidence != null ? `${Math.round(i.confidence * 100)}% · ` : ""}
                  {i.events} alert{i.events === 1 ? "" : "s"} · {ago(i.updated_at)}
                </span>
              </div>
              {i.manual_review ? <div className="mono text-[10.5px] text-sev-medium mt-0.5">manual review flagged</div> : null}
            </button>
          ))
        )}
      </div>
    </div>
  );
}
