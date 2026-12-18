import { useEffect, useRef, useState } from "react";
import { api, type ChatTurn } from "../api";
import { Markdown } from "./Common";

const SUGGESTIONS = [
  "Which responders are mandatory for a collision with smoke?",
  "What needs duty-officer approval, and what happens on timeout?",
  "Summarise the open incidents.",
  "When must the drone land?",
];

export function ChatPanel({ incidentId, operator, onClose }: { incidentId: string | null; operator: string; onClose: () => void }) {
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [q, setQ] = useState("");
  const [busy, setBusy] = useState(false);
  const end = useRef<HTMLDivElement>(null);
  // braces matter: scrollIntoView returns a Promise in current Chromium, and React would call it as the cleanup
  useEffect(() => {
    end.current?.scrollIntoView({ behavior: "smooth" });
  }, [turns, busy]);

  const ask = async (question: string) => {
    if (!question.trim() || busy) return;
    const history = turns;
    setTurns([...history, { role: "operator", text: question }]);
    setQ("");
    setBusy(true);
    try {
      // only answered exchanges go back as context (a failed answer is not something the model said),
      // and only the recent ones: the API takes at most 20 turns
      const context = history.filter((h, i) => h.meta !== "error" && history[i + 1]?.meta !== "error").slice(-12);
      const r = await api.chat(question, context, incidentId, operator);
      setTurns((t) => [
        ...t,
        {
          role: "assistant",
          text: r.answer,
          citations: r.citations,
          dropped: r.dropped_citations,
          tools: r.tools,
          meta: `${r.model} · ${r.llm_calls} calls · ${(r.ms / 1000).toFixed(1)} s`,
        },
      ]);
    } catch (e) {
      setTurns((t) => [...t, { role: "assistant", text: `Assistant unavailable: ${(e as Error).message}`, meta: "error" }]);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="panel flex flex-col h-full min-h-0 shadow-2xl shadow-black">
      <div className="flex items-center px-3 py-2 border-b border-ink-800">
        <span className="label">Operator assistant</span>
        <span className="ml-2 mono text-[10.5px] text-ink-400">read-only · cites the procedures{incidentId ? ` · context ${incidentId}` : ""}</span>
        <button className="ml-auto text-ink-400 hover:text-ink-100 text-[16px] leading-none" onClick={onClose} title="Close">
          ×
        </button>
      </div>
      <div className="flex-1 overflow-y-auto px-3 py-2 space-y-3 min-h-0">
        {!turns.length ? (
          <div className="space-y-1.5">
            <div className="text-[12px] text-ink-400">
              Ask about procedures or the live picture. Answers come from the knowledge base and the console's own data, with clause citations; the assistant cannot
              dispatch, approve or fly.
            </div>
            {SUGGESTIONS.map((s) => (
              <button key={s} className="block text-left text-[12px] text-accent hover:underline" onClick={() => ask(s)}>
                {s}
              </button>
            ))}
          </div>
        ) : null}
        {turns.map((t, i) =>
          t.role === "operator" ? (
            <div key={i} className="ml-8 rounded-md bg-ink-800 px-2.5 py-1.5 text-[12.5px]">
              {t.text}
            </div>
          ) : (
            <div key={i} className="mr-4 text-[12.5px] leading-relaxed">
              <Markdown text={t.text} dropped={t.dropped} />
              {t.citations?.length ? (
                <div className="mt-1 space-y-0.5">
                  {t.citations.map((c) => (
                    <details key={c.id}>
                      <summary className="cursor-pointer text-[11.5px]">
                        <span className="cite">{c.id}</span> <span className="text-ink-400">{c.heading.split(" > ").slice(-1)[0]}</span>
                      </summary>
                      <div className="text-[11.5px] text-ink-300 pl-2 border-l border-ink-700 mt-0.5">{c.text}</div>
                    </details>
                  ))}
                </div>
              ) : null}
              {t.dropped?.length ? (
                <div className="mono text-[10.5px] text-ink-400 mt-0.5">struck through: not found by a tool in this answer, so not shown as a source ({t.dropped.join(", ")})</div>
              ) : null}
              <div className="mono text-[10px] text-ink-400 mt-0.5">
                {t.tools?.length ? `tools: ${t.tools.map((x) => x.tool).join(", ")} · ` : ""}
                {t.meta}
              </div>
            </div>
          ),
        )}
        {busy ? <div className="text-[12px] text-ink-400 blink">searching the procedures…</div> : null}
        <div ref={end} />
      </div>
      <form
        className="flex gap-2 p-2 border-t border-ink-800"
        onSubmit={(e) => {
          e.preventDefault();
          ask(q);
        }}
      >
        <input className="input flex-1" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Ask the assistant…" disabled={busy} />
        <button className="btn btn-primary" disabled={busy || !q.trim()}>
          Ask
        </button>
      </form>
    </div>
  );
}
