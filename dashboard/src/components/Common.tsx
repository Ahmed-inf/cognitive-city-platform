import type { ReactNode } from "react";
import { SEV_COLOR, label } from "../api";

export function SevChip({ sev }: { sev?: string | null }) {
  if (!sev) return <span className="mono text-ink-400">--</span>;
  return (
    <span
      className="inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-[11px] font-semibold"
      style={{ color: SEV_COLOR[sev], background: `color-mix(in srgb, ${SEV_COLOR[sev]} 14%, transparent)` }}
    >
      <span className="w-1.5 h-1.5 rounded-full" style={{ background: SEV_COLOR[sev] }} />
      {sev}
    </span>
  );
}

const STATUS_COLOR: Record<string, string> = {
  new: "#7d8a99",
  analysing: "#38bdf8",
  awaiting_approval: "#fbbf24",
  resuming: "#38bdf8",
  active: "#34d399",
  rejected: "#a7b2be",
  closed: "#7d8a99",
  archived: "#3a4757",
};

export function StatusChip({ status }: { status: string }) {
  return (
    <span className="mono rounded px-1.5 py-0.5 whitespace-nowrap" style={{ color: STATUS_COLOR[status] ?? "#a7b2be", background: "#ffffff08" }}>
      {status === "analysing" || status === "resuming" ? <span className="blink">● </span> : null}
      {label(status)}
    </span>
  );
}

export function Section({ title, right, children }: { title: string; right?: ReactNode; children: ReactNode }) {
  return (
    <section className="border-t border-ink-800 px-3 py-2.5">
      <div className="flex items-center justify-between mb-1.5">
        <span className="label">{title}</span>
        {right}
      </div>
      {children}
    </section>
  );
}

export function ConfidenceBar({ percent, band }: { percent: number; band: string }) {
  const color = band === "High" ? "#34d399" : band === "Medium" ? "#fbbf24" : "#e8590c";
  return (
    <div className="flex items-center gap-2">
      <div className="h-1.5 flex-1 rounded bg-ink-800 overflow-hidden">
        <div className="h-full" style={{ width: `${percent}%`, background: color }} />
      </div>
      <span className="mono" style={{ color }}>
        {percent}% {band}
      </span>
    </div>
  );
}

export function Tabs<T extends string>({
  tabs,
  value,
  onChange,
}: {
  tabs: { id: T; label: string; badge?: number | string; warn?: boolean }[];
  value: T;
  onChange: (t: T) => void;
}) {
  return (
    <div className="flex gap-0.5 border-b border-ink-800 px-1.5 shrink-0">
      {tabs.map((t) => (
        <button
          key={t.id}
          onClick={() => onChange(t.id)}
          className={`px-2.5 py-2 text-[12px] font-medium border-b-2 -mb-px ${
            value === t.id ? "border-accent text-ink-100" : "border-transparent text-ink-400 hover:text-ink-300"
          }`}
        >
          {t.label}
          {t.badge ? <span className={`ml-1.5 mono text-[10px] ${t.warn ? "text-sev-medium" : "text-ink-400"}`}>{t.badge}</span> : null}
        </button>
      ))}
    </div>
  );
}

/** Very small markdown: paragraphs, bullets, bold, and [KB-xx §y] citations as chips. */
export function Markdown({ text, dropped = [] }: { text: string; dropped?: string[] }) {
  const inline = (s: string, key: number) => {
    // citations come as [KB-01 §4.3] or several in one bracket: [KB-01 §4.3, KB-05 §3.4]
    const parts = s.split(/(\*\*[^*]+\*\*|\[KB-\d+ §[\d.]+(?:\s*[,;]\s*KB-\d+ §[\d.]+)*\])/g);
    return (
      <span key={key}>
        {parts.map((p, i) =>
          p.startsWith("**") ? (
            <strong key={i}>{p.slice(2, -2)}</strong>
          ) : /^\[KB-\d+ §/.test(p) ? (
            <span key={i}>
              {p
                .slice(1, -1)
                .split(/\s*[,;]\s*/)
                .map((c) => (
                  <span key={c} className={`cite mr-0.5 ${dropped.includes(c) ? "line-through opacity-50" : ""}`} title={dropped.includes(c) ? "not verified: removed" : ""}>
                    {c}
                  </span>
                ))}
            </span>
          ) : (
            p
          ),
        )}
      </span>
    );
  };
  const blocks: ReactNode[] = [];
  let list: string[] = [];
  let ordered = false;
  const flush = () => {
    if (!list.length) return;
    const items = list.map((l, i) => <li key={i}>{inline(l, i)}</li>);
    blocks.push(ordered ? <ol key={blocks.length}>{items}</ol> : <ul key={blocks.length}>{items}</ul>);
    list = [];
  };
  for (const raw of text.split("\n")) {
    const line = raw.trim();
    const b = line.match(/^[-*•]\s+(.*)/);
    const n = line.match(/^\d+[.)]\s+(.*)/);
    if (b || n) {
      if (list.length && ordered !== !!n) flush();
      ordered = !!n;
      list.push((b ?? n)![1]);
    } else {
      flush();
      if (line) blocks.push(<p key={blocks.length}>{inline(line, 0)}</p>);
    }
  }
  flush();
  return <div className="md">{blocks}</div>;
}

export function ErrorLine({ error }: { error: string | null }) {
  return error ? <div className="text-[12px] text-sev-critical mt-1.5">{error}</div> : null;
}
