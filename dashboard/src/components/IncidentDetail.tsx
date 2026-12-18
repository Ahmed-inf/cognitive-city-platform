import { useEffect, useState } from "react";
import { api, label, time, words, type Action, type Drone, type IncidentDetail as Detail, type Mission, type TraceRow } from "../api";
import { ConfidenceBar, ErrorLine, Section, SevChip, StatusChip, Tabs } from "./Common";

type Tab = "overview" | "evidence" | "plan" | "trace";

export function IncidentDetail({
  inc,
  trace,
  operator,
  drone,
  missions,
}: {
  inc: Detail;
  trace: TraceRow[];
  operator: string;
  drone: Drone | null;
  missions: Mission[];
}) {
  const [tab, setTab] = useState<Tab>("overview");
  const [notice, setNotice] = useState<{ id: string; text: string; bad?: boolean } | null>(null);
  const r = inc.report;
  const mine = missions.filter((m) => m.incident_id === inc.incident_id);
  const working = ["new", "analysing", "resuming"].includes(inc.status);
  return (
    <div className="panel flex flex-col min-h-0 h-full">
      <div className="px-3 pt-3 pb-2">
        <div className="flex items-center gap-2">
          <span className="mono text-ink-300">{inc.incident_id}</span>
          <SevChip sev={inc.severity} />
          <StatusChip status={inc.status} />
          {inc.manual_review ? <span className="mono text-[10.5px] text-sev-medium">manual review</span> : null}
          <a className="ml-auto mono text-[11px] text-accent hover:underline" href={`/api/incidents/${inc.incident_id}/report.md`} target="_blank" rel="noreferrer">
            report.md
          </a>
        </div>
        <div className="text-[17px] font-semibold mt-1">{r?.incident_label ?? (inc.incident_type ? label(inc.incident_type) : "Assessing…")}</div>
        <div className="text-ink-400 text-[12px]">{inc.location_name ?? inc.location_id}</div>
        {r ? (
          <div className="mt-2">
            <ConfidenceBar percent={r.confidence.percent} band={r.confidence.band} />
          </div>
        ) : null}
        {working ? <AgentProgress inc={inc} trace={trace} /> : null}
      </div>
      <div className="overflow-y-auto flex-1 min-h-0 border-t border-ink-800 pt-2">
        {notice && notice.id === inc.incident_id ? (
          <div className={`mx-3 mb-2 text-[12px] rounded border px-2.5 py-1.5 ${notice.bad ? "border-sev-high/60 text-sev-high" : "border-accent/50 text-accent"}`}>
            {notice.text}
          </div>
        ) : null}
        {inc.status === "awaiting_approval" && inc.approval ? (
          <ApprovalCard key={`${inc.incident_id}:${inc.approval.run}`} inc={inc} operator={operator} drone={drone} onNotice={setNotice} />
        ) : null}
        <DroneTask inc={inc} drone={drone} missions={mine} operator={operator} />
        <div className="sticky top-0 z-[1] bg-ink-900">
          <Tabs
            tabs={[
              { id: "overview", label: "Assessment" },
              { id: "evidence", label: "Evidence", badge: inc.events.length },
              { id: "plan", label: "Plan", badge: r?.actions.length },
              { id: "trace", label: "Audit trace", badge: trace.length || undefined },
            ]}
            value={tab}
            onChange={setTab}
          />
        </div>
        {tab === "overview" && <Overview inc={inc} />}
        {tab === "evidence" && <EvidenceTab inc={inc} />}
        {tab === "plan" && <PlanTab inc={inc} />}
        {tab === "trace" && <TraceTab trace={trace} />}
      </div>
    </div>
  );
}

const STEPS: [string, string][] = [
  ["perception", "Perception"],
  ["investigation", "Investigation"],
  ["retrieve", "Policy search"],
  ["planning", "Planning"],
  ["policy_check", "Policy check"],
  ["dispatch", "Life-saving dispatch"],
  ["coordination", "Coordination"],
  ["request_approval", "Approval request"],
];
const AFTER: [string, string][] = [
  ["await_approval", "Decision recorded"],
  ["release", "Approved messages sent"],
  ["report", "Report"],
];

/** Which agent is working right now, from the live audit trace of the current run. */
function AgentProgress({ inc, trace }: { inc: Detail; trace: TraceRow[] }) {
  const done = new Set(trace.filter((t) => t.run === inc.current_run && t.kind === "node_output").map((t) => t.node));
  const steps = inc.status === "resuming" ? AFTER : STEPS;
  const current = steps.findIndex(([n]) => !done.has(n));
  return (
    <div className="mt-2 flex flex-wrap gap-x-2 gap-y-1 text-[10.5px] mono">
      {steps.map(([n, name], i) => (
        <span key={n} className={done.has(n) ? "text-emerald-400" : i === current ? "text-accent blink" : "text-ink-500"}>
          {done.has(n) ? "✓" : i === current ? "●" : "○"} {name}
        </span>
      ))}
    </div>
  );
}

function Overview({ inc }: { inc: Detail }) {
  const r = inc.report;
  if (!r)
    return (
      <div className="p-4 text-ink-400 text-[12px]">
        {inc.status === "analysing" || inc.status === "new" ? (
          <span className="blink">The agents are analysing this incident…</span>
        ) : (
          "No assessment yet."
        )}
      </div>
    );
  return (
    <>
      {r.draft ? (
        <div className="mx-3 mt-3 mono text-[10.5px] text-sev-medium">
          DRAFT · run {r.run} · the plan waits for the duty officer; final once decided
        </div>
      ) : null}
      <Section title="Situation">
        <p className="text-[12.5px] leading-relaxed">{r.situation ?? r.summary}</p>
      </Section>
      {r.outcome?.length ? (
        <Section title={r.draft ? "Done so far" : "Actions taken"}>
          <ul className="text-[12px] space-y-0.5">
            {r.outcome.map((o) => (
              <li key={o.title}>
                <span className="text-ink-400">{o.title}:</span> {o.items.join(", ")}
              </li>
            ))}
          </ul>
        </Section>
      ) : null}
      <Section title="Why this severity">
        <ul className="text-[12px] text-ink-300 space-y-1">
          {r.severity_reasons.map((s, i) => (
            <li key={i}>• {s}</li>
          ))}
        </ul>
      </Section>
      {r.hypothesis?.open_questions?.length ? (
        <Section title="Open questions">
          <ul className="text-[12px] text-ink-300 space-y-1">
            {r.hypothesis.open_questions.map((q, i) => (
              <li key={i}>• {q}</li>
            ))}
          </ul>
        </Section>
      ) : null}
      {r.related_incidents?.length ? (
        <Section title="Linked incidents">
          {r.related_incidents.map((l) => (
            <div key={l.incident_id} className="text-[12px]">
              <span className="mono text-accent">{l.incident_id}</span> <span className="mono text-ink-400">({label(l.link)})</span> {l.why}
            </div>
          ))}
        </Section>
      ) : null}
      <Section title="Confidence" right={<span className="mono text-[10.5px] text-ink-400">{r.confidence.method}</span>}>
        <table className="w-full text-[11.5px]">
          <tbody>
            {r.confidence.contributions.map((c, i) => (
              <tr key={i} className="border-b border-ink-800/60" title={c.why ?? ""}>
                <td className="py-1 mono">
                  {c.source}
                  {c.method === "reading" ? <span className="text-ink-500"> · looked up</span> : null}
                </td>
                <td className="text-ink-400">{words(c.relation)}</td>
                <td className="mono text-ink-400 text-right">rel {c.reliability}</td>
                <td className="mono text-right" style={{ color: c.delta_logit >= 0 ? "#34d399" : "#e8590c" }}>
                  {c.delta_logit >= 0 ? "+" : ""}
                  {c.delta_logit.toFixed(2)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </Section>
      <Section title="Model use">
        <div className="mono text-[11px] text-ink-400">
          {r.llm.calls} calls · {r.llm.failed} failed · {r.llm.seconds}s · {r.llm.models.join(", ")}
          {r.policy_check ? ` · policy check: ${r.policy_check.attempts} attempt(s)` : ""}
        </div>
        {r.degraded.length ? <div className="text-[11.5px] text-sev-medium mt-1">Degraded: {r.degraded.join("; ")}</div> : null}
      </Section>
      {r.approval ? (
        <Section title="Duty officer">
          <div className="text-[12px]">
            <b className="capitalize">{r.approval.decision}</b> by {r.approval.officer} at {time(r.approval.decided_at)}
            {r.approval.note ? <div className="text-ink-300">“{r.approval.note}”</div> : null}
          </div>
        </Section>
      ) : null}
    </>
  );
}

function EvidenceTab({ inc }: { inc: Detail }) {
  const byId = new Map((inc.report?.evidence ?? []).map((e) => [e.event_id, e]));
  const REL: Record<string, string> = { direct: "#34d399", consistent: "#38bdf8", conflicting: "#e03131", not_observed: "#e8590c" };
  return (
    <div>
      {inc.events.map((e) => {
        const ev = byId.get(e.event_id);
        const frames = e.media?.keyframes ?? [];
        return (
          <div key={e.event_id} className="px-3 py-2.5 border-b border-ink-800/70">
            <div className="flex items-center gap-2">
              <span className="font-medium">{label(e.event_type)}</span>
              <span className="mono text-[10.5px] text-ink-400">
                {e.source_type}:{e.source_id}
              </span>
              {ev ? (
                <span className="mono text-[10.5px] ml-auto" style={{ color: REL[ev.relation] ?? "#a7b2be" }}>
                  {words(ev.relation)} · {words(ev.read_by)}
                </span>
              ) : (
                <span className="mono text-[10.5px] ml-auto text-ink-400">new: not assessed yet</span>
              )}
            </div>
            <div className="text-[12px] text-ink-300 mt-0.5">{e.description}</div>
            {ev?.why ? <div className="text-[11.5px] text-ink-400 mt-0.5">{ev.why}</div> : null}
            {e.payload?.mode === "replay" ? <div className="mono text-[10.5px] text-drone mt-0.5">recorded drone clip (replay)</div> : null}
            {e.payload?.upload_job ? <div className="mono text-[10.5px] text-ink-400 mt-0.5">from uploaded video {String(e.payload.upload_job)}</div> : null}
            {frames.length ? (
              <div className="flex gap-1 mt-1.5 overflow-x-auto">
                {frames.map((f) => (
                  <a key={f} href={`/media/${f}`} target="_blank" rel="noreferrer">
                    <img src={`/media/${f}`} className="h-14 rounded border border-ink-700" loading="lazy" />
                  </a>
                ))}
              </div>
            ) : null}
            {e.media?.clip_uri ? (
              <a className="mono text-[10.5px] text-accent hover:underline" href={`/media/${e.media.clip_uri}`} target="_blank" rel="noreferrer">
                annotated clip{e.media.video_offset_s != null ? ` @ ${e.media.video_offset_s}s` : ""}
              </a>
            ) : null}
            <div className="mono text-[10.5px] text-ink-400 mt-0.5">
              {time(e.timestamp)} · conf {Math.round(e.confidence * 100)}%
            </div>
          </div>
        );
      })}
    </div>
  );
}

const KIND_COLOR: Record<string, string> = { dispatch: "#e8590c", escalation: "#e03131", notify: "#38bdf8", drone_verification: "#a78bfa" };

function ActionRow({ a }: { a: Action }) {
  return (
    <div className="px-3 py-2 border-b border-ink-800/70">
      <div className="flex items-center gap-2">
        <span className="mono text-[10.5px] uppercase" style={{ color: KIND_COLOR[a.kind] ?? "#a7b2be" }}>
          {label(a.kind)}
        </span>
        {a.priority ? <span className="mono text-[10.5px] text-ink-400">{a.priority}</span> : null}
        {a.needs_approval ? <span className="mono text-[10.5px] text-sev-medium">needs approval</span> : null}
        {a.status ? <span className="mono text-[10.5px] text-ink-400 ml-auto">{label(a.status)}</span> : null}
      </div>
      <div className="text-[11px] text-ink-400">{words(a.responder)}
      </div>
      <div className="text-[12px] mt-0.5">{a.action}</div>
      <div className="flex flex-wrap gap-1 mt-1">
        {a.citations.map((c) => (
          <span key={c} className="cite">
            {c}
          </span>
        ))}
      </div>
    </div>
  );
}

function PlanTab({ inc }: { inc: Detail }) {
  const r = inc.report;
  if (!r) return <div className="p-4 text-ink-400 text-[12px]">No plan yet.</div>;
  return (
    <>
      {r.actions.map((a, i) => (
        <ActionRow key={i} a={a} />
      ))}
      {r.vms?.en?.length ? (
        <Section title="Road sign (VMS)">
          <div className="flex gap-3">
            <div className="mono bg-black text-amber-400 px-2 py-1 rounded text-[11px] leading-tight">{r.vms.en.map((l, i) => <div key={i}>{l}</div>)}</div>
            <div className="mono bg-black text-amber-400 px-2 py-1 rounded text-[11px] leading-tight" dir="rtl">
              {r.vms.ar.map((l, i) => (
                <div key={i}>{l}</div>
              ))}
            </div>
          </div>
        </Section>
      ) : null}
      <Section title="Messages">
        {r.messages.map((m, i) => (
          <div key={i} className="text-[11.5px] mb-1.5">
            <span className="mono text-ink-400">
              {words(m.recipient)} · {words(m.mode)} · {time(m.sent_at)}
            </span>
            <div className="text-ink-300">{m.message_en}</div>
          </div>
        ))}
      </Section>
      <Section title="Supporting sources">
        {r.supporting_sources.map((s) => (
          <details key={s.chunk_id} className="mb-1">
            <summary className="cursor-pointer text-[12px]">
              <span className="cite">{s.chunk_id}</span> <span className="text-ink-400">{s.section}</span>
            </summary>
            <div className="text-[11.5px] text-ink-300 mt-1 pl-2 border-l border-ink-700">{s.excerpt}</div>
          </details>
        ))}
      </Section>
    </>
  );
}

function TraceTab({ trace }: { trace: TraceRow[] }) {
  if (!trace.length) return <div className="p-4 text-ink-400 text-[12px]">No steps recorded yet.</div>;
  return (
    <div className="px-3 py-2">
      {trace.map((t) => {
        const p = t.payload ?? {};
        let detail = "";
        if (t.kind === "llm_call") detail = `${p.model} · ${p.latency_ms} ms · ${p.input_tokens ?? 0}→${p.output_tokens ?? 0} tok${p.ok ? "" : " · FAILED " + p.error}`;
        else if (t.kind === "tool_call") detail = `${p.tool}(${JSON.stringify(p.args)})`;
        else if (t.kind === "node_output") detail = `${p.ms} ms`;
        else if (t.kind === "retrieval") detail = (p.chunks ?? []).map((c: any) => c[0]).join(", ");
        else if (t.kind === "decision") detail = `${p.decision} by ${p.officer}`;
        else if (t.kind === "message") detail = `${p.recipient} (${p.mode})`;
        else if (t.kind === "observation") detail = p.summary ?? "";
        return (
          <div key={t.id} className="flex gap-2 py-1 border-b border-ink-800/60 text-[11.5px]">
            <span className="mono text-ink-400 w-16 shrink-0">{time(t.at)}</span>
            <span className="mono w-6 text-ink-400 shrink-0">r{t.run}</span>
            <span className="w-28 shrink-0 font-medium">{t.node}</span>
            <span className={`mono w-20 shrink-0 ${t.kind === "error" ? "text-sev-critical" : "text-accent"}`}>{t.kind}</span>
            <span className="text-ink-300 break-all">{detail}</span>
          </div>
        );
      })}
    </div>
  );
}

type Notice = { id: string; text: string; bad?: boolean } | null;

function ApprovalCard({ inc, operator, drone, onNotice }: { inc: Detail; operator: string; drone: Drone | null; onNotice: (n: Notice) => void }) {
  const req = inc.approval!;
  const [picked, setPicked] = useState<Set<number>>(new Set(req.actions.map((a) => a.index ?? -1)));
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [left, setLeft] = useState(0);
  useEffect(() => {
    const tick = () => setLeft(Math.max(0, req.timeout_s - (Date.now() - new Date(req.requested_at).getTime()) / 1000));
    tick();
    const t = window.setInterval(tick, 1000);
    return () => window.clearInterval(t);
  }, [req.requested_at, req.timeout_s]);
  // who has already been told, so the officer knows what is NOT waiting on them
  const done = (inc.report?.actions ?? []).filter((a) => ["sent", "sent_earlier"].includes(a.status ?? ""));
  const alerted = [...new Set(done.filter((a) => a.kind === "dispatch").map((a) => words(a.responder)))];
  const notified = [...new Set(done.filter((a) => a.kind !== "dispatch").map((a) => words(a.responder)))];
  const online = drone && drone.state !== "offline";
  const decide = async (decision: "approve" | "reject") => {
    if (!operator.trim()) return setError("type your name in the Operator box first");
    setBusy(true);
    setError(null);
    try {
      const all = picked.size === req.actions.length;
      const r = await api.decide(inc.incident_id, {
        decision: decision === "approve" && !all ? "edit" : decision,
        officer: operator,
        note,
        actions: decision === "reject" ? [] : all ? null : [...picked],
      });
      const what = decision === "reject" ? "Rejected" : all ? "Approved" : `Approved ${picked.size} of ${req.actions.length}`;
      if (r.flight?.error) onNotice({ id: inc.incident_id, text: `${what}. The drone did not launch: ${r.flight.error}. Use Request drone when it is ready.`, bad: true });
      else if (r.flight?.mission_id) onNotice({ id: inc.incident_id, text: `${what}. Drone flight ${r.flight.mission_id} is launching (KB-03 §10.4).` });
      else onNotice({ id: inc.incident_id, text: `${what} as ${operator}. The approved messages go out now.` });
    } catch (e) {
      setError(String((e as Error).message));
      setBusy(false);
    }
  };
  const mins = Math.floor(left / 60);
  return (
    <div className="mx-3 mb-2 rounded-md border border-amber-500/60 bg-amber-500/5 p-2.5">
      <div className="flex items-center">
        <span className="label text-amber-400">Your decision is needed</span>
        <span className={`ml-auto mono text-[11px] ${left < 60 ? "text-sev-high" : "text-amber-300"}`}>
          {left > 0 ? `${mins}:${String(Math.floor(left % 60)).padStart(2, "0")} left` : "timing out…"}
        </span>
      </div>
      {alerted.length || notified.length ? (
        <div className="text-[11.5px] text-ink-300 mt-1">
          {alerted.length ? <div>Already dispatched: {alerted.join(", ")} (life-saving dispatch never waits, KB-02 §5.1)</div> : null}
          {notified.length ? <div className="text-ink-400">Already notified: {notified.join(", ")}</div> : null}
        </div>
      ) : null}
      <div className="text-[11px] text-ink-400 mt-1">Untick anything you do not approve. If nobody decides in time: {req.on_timeout}.</div>
      <div className="mt-1.5 space-y-1.5">
        {req.actions.map((a) => (
          <label key={a.index} className="flex gap-2 text-[12px] items-start cursor-pointer">
            <input
              type="checkbox"
              className="mt-0.5 accent-teal-500"
              checked={picked.has(a.index ?? -1)}
              onChange={(e) => {
                const s = new Set(picked);
                if (e.target.checked) s.add(a.index ?? -1);
                else s.delete(a.index ?? -1);
                setPicked(s);
              }}
            />
            <span>
              <span className="mono text-[10.5px] uppercase text-amber-300">{label(a.kind)}</span> {a.action}
              {a.kind === "drone_verification" ? (
                <span className="block text-[11px] text-drone">
                  {online ? "Approving this launches the drone now (your approval is the flight confirmation, KB-03 §10.4)." : "The drone is offline: the approval is recorded; launch it later with Request drone."}
                </span>
              ) : null}
            </span>
          </label>
        ))}
      </div>
      <input className="input w-full mt-2" placeholder="Note for the record (optional)" value={note} onChange={(e) => setNote(e.target.value)} />
      <div className="flex gap-2 mt-2 items-center">
        <button className="btn btn-primary" disabled={busy || picked.size === 0} onClick={() => decide("approve")}>
          {picked.size === req.actions.length ? "Approve all" : `Approve ${picked.size} selected`}
        </button>
        <button className="btn btn-danger" disabled={busy} onClick={() => decide("reject")}>
          Reject all
        </button>
        <span className="ml-auto text-[11px] text-ink-400">as {operator || "?"}</span>
      </div>
      <ErrorLine error={error} />
    </div>
  );
}

function DroneTask({ inc, drone, missions, operator }: { inc: Detail; drone: Drone | null; missions: Mission[]; operator: string }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const recommended = inc.report?.actions.some((a) => a.kind === "drone_verification");
  const inApproval = inc.status === "awaiting_approval" && inc.approval?.actions.some((a) => a.kind === "drone_verification");
  const active = missions.find((m) => !["landed", "aborted", "failed"].includes(m.state));
  const last = missions[0];
  const online = drone && drone.state !== "offline";
  const busyElsewhere = drone && !["idle", "landed", "aborted", "failed"].includes(drone.state) && !active;
  const closed = ["closed", "archived", "rejected"].includes(inc.status);
  if (!recommended && !missions.length && closed) return null;
  const request = async () => {
    if (!operator.trim()) return setError("type your name in the Operator box first");
    setBusy(true);
    setError(null);
    try {
      await api.requestDrone(inc.incident_id, operator);
    } catch (e) {
      setError(String((e as Error).message));
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="mx-3 mb-2 rounded-md border border-drone/40 bg-drone/5 px-2.5 py-2">
      <div className="flex items-center gap-2">
        <span className="label text-drone">Drone verification</span>
        {recommended ? <span className="mono text-[10.5px] text-ink-400">recommended (KB-03 §10.1)</span> : null}
        <span className="ml-auto mono text-[10.5px] text-ink-400">
          {drone ? `${drone.drone_id}: ${online ? label(drone.state) : "offline"}${drone.status.mode === "replay" ? " (replay)" : ""}` : "no drone"}
        </span>
      </div>
      {active ? (
        <div className="text-[12px] mt-1">
          <span className="mono text-drone">{active.mission_id}</span> {label(active.state)} · {active.status.message ?? ""}
          <span className="text-ink-400"> (live feed in the Drone tab under the map)</span>
        </div>
      ) : last ? (
        <div className="text-[11.5px] text-ink-400 mt-1">
          Last flight {last.mission_id}: {label(last.state)}
          {last.abort_reason ? ` (${last.abort_reason})` : ""} {last.verdict_event_id ? "· its verdict is in the evidence" : ""}
        </div>
      ) : null}
      {!active && !closed ? (
        inApproval ? (
          <div className="text-[11.5px] text-ink-400 mt-1">
            {online
              ? "Part of the decision above: approving the drone verification launches the flight."
              : "Part of the decision above. The drone is offline, so approving records the decision only; launch it with Request drone once the edge service is running."}
          </div>
        ) : (
          <div className="flex items-center gap-2 mt-1.5">
            <button className="btn" disabled={busy || !online || !!busyElsewhere} onClick={request} title="KB-03 §10.4: every flight is confirmed by an operator">
              {busy ? "Sending…" : last ? "Fly again" : "Request drone"}
            </button>
            <span className="text-[11px] text-ink-400">
              {!online ? "drone offline: start the edge service" : busyElsewhere ? "the drone is on another flight" : `observe-only, about 60 s, confirmed by ${operator || "?"}`}
            </span>
          </div>
        )
      ) : null}
      <ErrorLine error={error} />
    </div>
  );
}
