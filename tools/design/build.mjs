// Builds every diagram of the design package, light (documents) and dark (slides), as SVG,
// and renders 2x PNGs with the installed Microsoft Edge.   node build.mjs [name ...]

import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright-core";
import { B, Canvas, L, R, T } from "./lib.mjs";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..", "..");
const OUT = join(ROOT, "docs", "diagrams");

const LEGEND = [
  ["source", "City data"],
  ["edge", "Edge AI"],
  ["agent", "Agentic AI"],
  ["physical", "Physical AI"],
  ["policy", "Policy and rules"],
  ["data", "Data and messaging"],
  ["human", "People"],
];

// 1. The solution at a glance -------------------------------------------------------------------
function context(theme) {
  const c = new Canvas(1000, 486, theme);
  // sources
  c.frame(8, 8, 186, 376, "City sources", "source");
  const cam = c.box(18, 38, 166, 50, { icon: "cctv", title: "Traffic cameras", sub: "video, 24–30 fps", tone: "source" });
  const drone = c.box(18, 98, 166, 50, { icon: "drone", title: "Drone", sub: "sent by an operator", tone: "physical" });
  const sen = c.box(18, 192, 166, 50, { icon: "wind", title: "Sensors", sub: "PM10, smoke, CO, wind", tone: "source" });
  const cad = c.box(18, 254, 166, 50, { icon: "phone-call", title: "911 / CAD calls", sub: "call text, location", tone: "source" });
  const cit = c.box(18, 316, 166, 50, { icon: "message-square-warning", title: "Citizen reports", sub: "app text, GPS", tone: "source" });

  // edge
  c.frame(214, 8, 214, 212, "Edge box · Intel Core Ultra", "edge");
  const det = c.box(224, 38, 194, 50, { icon: "cpu", title: "Detect on the NPU", sub: "YOLO11s, 19 ms a frame", tone: "edge" });
  const trk = c.box(224, 98, 194, 50, { icon: "scan-eye", title: "Track, apply rules", sub: "ByteTrack, 5 event rules", tone: "edge" });
  const brg = c.box(224, 158, 194, 50, { icon: "shield-check", title: "Drone bridge", sub: "flight limits enforced here", tone: "physical" });
  const mq = c.box(214, 254, 214, 50, { icon: "radio-tower", title: "MQTT 5 broker", sub: "events, status, commands", tone: "data" });

  // centre
  c.frame(452, 8, 540, 376, "Operations centre", "agent");
  c.frame(464, 36, 516, 136, "Four agents · LangGraph", "agent", { dash: "4 3" });
  const names = [
    ["scan-eye", "Perception", "reads text and frames"],
    ["search", "Investigation", "tools, correlation"],
    ["clipboard-list", "Planning", "type, severity, actions"],
    ["send", "Coordination", "messages, approvals"],
  ];
  const ag = names.map(([icon, title, sub], i) =>
    c.box(474 + i * 126, 62, 118, 80, { icon, title, sub, tone: "agent", center: true }),
  );
  for (let i = 0; i < 3; i++) c.arrow([R(ag[i]), L(ag[i + 1])], { tone: "agent" });
  c.text(722, 161, "between them, code: evidence fusion · minimum severity · mandatory responders · approval rules", {
    size: 10.5, color: c.tone("policy").line, anchor: "middle", weight: 600,
  });
  const pg = c.box(464, 192, 170, 50, { icon: "database", title: "Postgres", sub: "events, KB, jobs, trace", tone: "data" });
  const wk = c.box(464, 254, 170, 50, { icon: "server", title: "Worker", sub: "validate, store once", tone: "data" });
  const kb = c.box(646, 192, 160, 50, { icon: "file-text", title: "Policy RAG", sub: "5 docs, 200 clauses", tone: "policy" });
  const llm = c.box(818, 192, 162, 50, { icon: "brain", title: "Language models", sub: "behind one interface", tone: "agent" });
  const api = c.box(646, 322, 160, 50, { icon: "map", title: "API and console", sub: "map, approvals, trace", tone: "data" });

  // outputs
  const pub = c.box(464, 420, 170, 50, { icon: "traffic-cone", title: "Traffic and public", sub: "diversions, signs", tone: "out" });
  const off = c.box(646, 420, 160, 50, { icon: "user-check", title: "Duty officer", sub: "decides, by name", tone: "human" });
  const ems = c.box(818, 420, 174, 50, { icon: "siren", title: "Emergency services", sub: "997 · 998 · 993", tone: "out" });

  // flows
  c.arrow([R(cam), [224, 63]], { tone: "edge" });
  c.arrow([R(drone), [204, 123], [204, 183], L(brg)], { tone: "physical" });
  for (const s of [sen, cad, cit]) c.arrow([R(s), [202, s.y + 25], [202, 279]], { tone: "source", width: 1.3, head: false });
  c.arrow([[202, 279], L(mq)], { tone: "source" });
  c.arrow([[288, 220], [288, 254]], { tone: "edge", label: "events only", side: "left", at: 0.5 });
  c.arrow([[386, 254], [386, 208]], { tone: "physical", dash: "5 3", label: "flight", side: "right", at: 0.55 });
  c.arrow([R(mq), L(wk)], { tone: "data" });
  c.arrow([T(wk), B(pg)], { tone: "data" });
  c.arrow([T(pg), [549, 172]], { tone: "data", head: false, width: 2 });
  c.arrow([T(kb), [726, 172]], { tone: "policy" });
  c.arrow([T(llm), [899, 172]], { tone: "agent", head: false, width: 2 });
  c.arrow([R(pg, 12), [640, 229], [640, 347], L(api)], { tone: "data" });
  c.arrow([B(api), T(off)], { tone: "human", both: true, label: "approve · reject", side: "left" });
  c.arrow([[549, 384], T(pub)], { tone: "out", label: "after approval", side: "left" });
  c.arrow([[905, 384], T(ems)], { tone: "out", label: "dispatched at once", side: "left" });
  c.legend(12, 440, LEGEND.slice(0, 4));
  c.legend(12, 462, LEGEND.slice(4));
  return c;
}

// 2. Agent interaction: the graph, who decides each step, the pause and the drone loop ----------
function agents(theme) {
  const c = new Canvas(1000, 520, theme);
  const W = 172, H = 84;
  const col = (i) => 22 + i * 194;
  const who = { model: "agent", code: "policy", person: "human" };
  const node = (i, y, icon, title, sub, tone, by) => {
    const b = c.box(col(i), y, W, H, { icon, title, sub, tone, center: true });
    by.forEach((k, j) => c.badge(b.x + b.w - 6 - j * 52, b.y - 8, k, who[k]));
    return b;
  };
  const note = (b, lines) =>
    lines.forEach((l, i) => c.text(b.x + b.w / 2, b.y + b.h + 18 + i * 14, l, { size: 11, color: c.t.muted, anchor: "middle" }));

  // run, top row left to right
  const evs = node(0, 40, "radio-tower", "New evidence", "joins an incident", "data", ["code"]);
  const per = node(1, 40, "scan-eye", "Perception", "one observation per event", "agent", ["model", "code"]);
  const inv = node(2, 40, "search", "Investigation", "hypothesis, relations", "agent", ["model"]);
  const ret = node(3, 40, "file-text", "Retrieve policy", "clauses for this case", "policy", ["code"]);
  const pln = node(4, 40, "clipboard-list", "Planning", "type, severity, actions", "agent", ["model"]);
  note(evs, ["same place, time window", "and type: one incident"]);
  note(per, ["text by the model; camera,", "sensor events by rules"]);
  note(inv, ["tools: nearby events, sensor", "history, traffic flow, weather"]);
  note(ret, ["BM25 + vectors + reranker", "→ clause ids it may cite"]);
  [evs, per, inv, ret, pln].reduce((a, b) => (c.arrow([R(a), L(b)], { tone: "agent" }), b));

  // bottom row right to left
  const chk = node(4, 250, "shield-check", "Policy check", "rules in code", "policy", ["code"]);
  const crd = node(3, 250, "send", "Coordination", "dispatch, notify, drafts", "agent", ["model", "code"]);
  const dec = node(2, 250, "user-check", "Duty officer", "approve, edit, reject", "human", ["person"]);
  const rel = node(1, 250, "repeat", "Release", "send what was approved", "data", ["code"]);
  const rep = node(0, 250, "file-text", "Report", "assessment, trace", "data", ["code"]);
  c.arrow([B(pln), T(chk)], { tone: "policy" });
  c.arrow([R(chk, -14), [col(4) + W + 10, 278], [col(4) + W + 10, 96], R(pln, 14)], { tone: "policy", dash: "5 3" });
  c.text(col(4) + W / 2 + 12, 186, "rule missed:", { size: 10.5, weight: 600, color: c.tone("policy").line });
  c.text(col(4) + W / 2 + 12, 200, "retry, max 2", { size: 10.5, weight: 600, color: c.tone("policy").line });
  [chk, crd, dec, rel, rep].reduce((a, b) => (c.arrow([L(a), R(b)], { tone: "agent" }), b));
  note(chk, ["minimum severity, mandatory", "responders, citations retrieved"]);
  note(crd, ["life-saving dispatch now;", "gated messages drafted"]);
  note(dec, ["interrupt() pauses the graph;", "escalation proceeds at 3 min"]);
  note(rel, ["sends the approved text;", "drone approval = launch"]);
  note(rep, ["confidence by evidence", "fusion; every step traced"]);

  // physical loop
  const drn = c.box(col(1), 410, W, 62, { icon: "drone", title: "Drone flight", sub: "verdict after 10 s on scene", tone: "physical" });
  c.arrow([[rel.x + 10, rel.y + H], [rel.x + 10, drn.y]], { tone: "physical", dash: "5 3" });
  c.arrow([L(drn), [10, 441], [10, 82], L(evs)], {
    tone: "physical", dash: "5 3", label: "verdict = new evidence → run 2", side: "above", at: 0.165,
  });
  // shared services
  c.frame(col(2), 398, 3 * 196 - 24, 86, "Shared by every node", "neutral", { dash: "4 3" });
  c.box(col(2) + 12, 424, 170, 50, { icon: "brain", title: "Language models", sub: "one client, fallbacks", tone: "agent" });
  c.box(col(3) + 12, 424, 170, 50, { icon: "database", title: "Checkpoints", sub: "resume after a crash", tone: "data" });
  c.box(col(4) + 12, 424, 160, 50, { icon: "layers", title: "Audit trace", sub: "every call and rule", tone: "data" });
  return c;
}

// 3. Data flow: what moves where, and what is stored ---------------------------------------------
function dataflow(theme) {
  const c = new Canvas(1000, 660, theme);
  const s1 = c.box(16, 40, 164, 54, { icon: "cctv", title: "Cameras, drone", sub: "video", tone: "source" });
  const s2 = c.box(16, 250, 164, 54, { icon: "wind", title: "Sensors, 911, app", sub: "readings, call text", tone: "source" });
  const p1 = c.box(212, 40, 180, 54, { icon: "cpu", title: "Edge pipeline", sub: "detect, track, outbox", tone: "edge" });
  const ms = c.box(262, 140, 130, 54, { icon: "hard-drive", title: "Media store", sub: "keyframes, clips", tone: "data", solid: true });
  const p2 = c.box(212, 250, 180, 54, { icon: "radio-tower", title: "MQTT broker", sub: "events, commands", tone: "data" });
  const p4 = c.box(440, 40, 170, 54, { icon: "bot", title: "Agent runner", sub: "4 agents, LangGraph", tone: "agent" });
  const p3 = c.box(440, 250, 170, 54, { icon: "server", title: "Worker", sub: "validate, store once", tone: "data" });
  const x1 = c.box(650, 40, 162, 54, { icon: "brain", title: "Model API", sub: "this incident only", tone: "agent" });
  const p5 = c.box(650, 250, 162, 54, { icon: "network", title: "API", sub: "REST, WebSocket", tone: "data" });
  const o1 = c.box(840, 40, 150, 54, { icon: "siren", title: "Agencies", sub: "messages, signs", tone: "out" });
  const h1 = c.box(840, 250, 150, 54, { icon: "user-check", title: "Duty officer", sub: "console", tone: "human" });
  const kb = c.box(840, 392, 150, 54, { icon: "file-text", title: "Policy docs", sub: "5 documents", tone: "policy" });
  // the central store
  const db = { x: 440, y: 366, w: 372, h: 104 };
  c.rect(db.x, db.y, db.w, db.h, { fill: c.tone("data").fill, stroke: c.tone("data").line, r: 10, width: 1.4 });
  c.icon("database", db.x + 12, db.y + 12, 20, c.tone("data").line);
  c.text(db.x + 40, db.y + 27, "Postgres + pgvector", { size: 13.5, weight: 650 });
  const tables = ["events", "incidents", "jobs (leases)", "checkpoints", "trace", "kb_chunks", "drone_missions", "uploads"];
  tables.forEach((name, i) => {
    const x = db.x + 14 + (i % 4) * 89, y = db.y + 44 + Math.floor(i / 4) * 26;
    c.rect(x, y, 86, 20, { fill: c.t.page, stroke: c.t.rule, r: 5 });
    c.text(x + 43, y + 14, name, { size: 9.6, anchor: "middle", mono: true, color: c.t.muted });
  });

  const f = (pts, n, at, opts = {}) => {
    c.arrow(pts, { tone: "neutral", ...opts });
    const segs = pts.slice(1).map((q, i) => [pts[i], q]);
    const [[ax, ay], [bx, by]] = segs[at[0]];
    c.step(n, ax + (bx - ax) * at[1], ay + (by - ay) * at[1], opts.tone && opts.tone !== "neutral" ? opts.tone : "agent");
  };
  f([R(s1), L(p1)], 1, [0, 0.5], { tone: "edge" });
  f([B(p1, 25), T(ms)], 2, [0, 0.5], { tone: "edge" });
  f([[226, 94], [226, 250]], 3, [0, 0.55], { tone: "edge", both: true });
  f([R(s2), L(p2)], 4, [0, 0.5], { tone: "source" });
  f([R(p2), L(p3)], 5, [0, 0.5], { both: true });
  f([B(p3), [525, db.y]], 6, [0, 0.5]);
  f([R(p4, 16), [628, 83], [628, db.y]], 7, [1, 0.62], { both: true });
  f([R(p4), L(x1)], 8, [0, 0.5], { tone: "agent", both: true });
  f([T(p4), [525, 18], [915, 18], T(o1)], 9, [1, 0.5], { tone: "out" });
  f([[731, db.y], B(p5)], 10, [0, 0.5], { both: true });
  f([R(p5), L(h1)], 11, [0, 0.5], { tone: "human", both: true });
  f([T(p5, -40), [691, 226], [300, 226], [300, 250]], 12, [1, 0.3], { tone: "physical", dash: "5 3" });
  f([R(ms, -10), [420, 157], [420, 80], [440, 80]], 13, [1, 0.5], { tone: "data" });
  f([R(ms, 10), [668, 177], [668, 250]], 13, [0, 0.55], { tone: "data" });
  f([L(kb), [db.x + db.w, 419]], 14, [0, 0.5], { tone: "policy" });

  // key
  const key = [
    "Video frames: processed where they are recorded, never sent",
    "Keyframes and uploaded clips (shared folder in the demo; object storage in production)",
    "Events up as CityEvent JSON (QoS 1, outbox until stored); commands down",
    "Sensor readings, 911 call text, citizen reports as CityEvent JSON",
    "Events to a worker; a stored confirmation back to the edge",
    "Event, incident link and analysis job in one transaction (idempotent by event id)",
    "Job lease; events and readings in; checkpoints, trace and report out",
    "Prompt with this incident's evidence only; a validated structured answer",
    "Dispatch and notifications at once; gated messages only after approval",
    "Change notifications (LISTEN/NOTIFY) out; the officer's decision in, as a resume job",
    "Incident, report and trace to the console; approve, edit or reject back",
    "Drone command to the edge through the broker; the verdict returns as flow 3",
    "Keyframes read by the vision model and shown in the console",
    "Policy clauses, vectors and BM25 terms, ingested once per document change",
  ];
  c.text(16, 506, "KEY", { size: 10.5, weight: 700, color: c.t.muted });
  key.forEach((k, i) => {
    const x = 16 + (i >= 7 ? 492 : 0), y = 530 + (i % 7) * 18;
    c.step(i + 1, x + 9, y - 4, "data");
    c.text(x + 24, y, k, { size: 11, color: c.t.muted });
  });
  return c;
}

// 4. Policy RAG: ingestion and retrieval ---------------------------------------------------------
function rag(theme) {
  const c = new Canvas(1000, 410, theme);
  c.frame(8, 8, 984, 132, "Ingest · once per document change", "policy", { dash: "4 3" });
  const docs = c.box(22, 48, 160, 62, { icon: "file-text", title: "5 policy docs", sub: "about 13 pages", tone: "policy" });
  const chk = c.box(214, 48, 200, 62, { icon: "layers", title: "Clause chunker", sub: ["1 numbered clause = 1 chunk", "id KB-02 §5.1, heading path"], tone: "policy" });
  const emb = c.box(446, 36, 200, 42, { icon: "brain", title: "gemini-embedding-2", tone: "agent" });
  const bm = c.box(446, 86, 200, 42, { icon: "search", title: "BM25 term statistics", tone: "data" });
  const st = c.box(678, 48, 300, 62, { icon: "database", title: "Postgres · kb_chunks", sub: ["200 clauses: text, 768-d vector,", "BM25 terms; removed docs pruned"], tone: "data" });
  c.arrow([R(docs), L(chk)], { tone: "policy" });
  c.arrow([R(chk), [430, 79], [430, 57], L(emb)], { tone: "policy" });
  c.arrow([[430, 79], [430, 107], L(bm)], { tone: "policy" });
  c.arrow([R(emb), [662, 57], [662, 79], L(st)], { tone: "agent" });
  c.arrow([R(bm), [662, 107], [662, 79]], { tone: "data", head: false });

  c.frame(8, 160, 984, 140, "Query · every incident and every assistant question", "agent", { dash: "4 3" });
  const q = c.box(20, 212, 128, 62, { icon: "message-square-warning", title: "Question", sub: ["incident type,", "signals or text"], tone: "agent" });
  const d1 = c.box(176, 190, 140, 50, { icon: "brain", title: "Dense top 20", sub: "pgvector, exact scan", tone: "agent" });
  const b1 = c.box(176, 246, 140, 50, { icon: "search", title: "BM25 top 20", sub: "in SQL, by rarity", tone: "data" });
  const pool = c.box(344, 212, 140, 62, { icon: "git-branch", title: "Candidates", sub: ["equal-weight RRF,", "top 20"], tone: "data" });
  const rr = c.box(512, 212, 158, 62, { icon: "cpu", title: "Cross-encoder", sub: ["MiniLM-L6, OpenVINO;", "re-scores 20 in 66 ms"], tone: "edge" });
  const fin = c.box(698, 212, 136, 62, { icon: "list-ordered", title: "Final order", sub: ["RRF: dense ×2", "+ re-scored list"], tone: "agent" });
  const out = c.box(862, 198, 120, 90, { icon: "shield-check", title: "Planning", sub: ["cites clause ids;", "others dropped", "by the check"], tone: "policy" });
  c.arrow([R(q), [162, 243], [162, 217], L(d1)], { tone: "agent" });
  c.arrow([[162, 243], [162, 269], L(b1)], { tone: "agent" });
  c.arrow([R(d1), [330, 217], [330, 243], L(pool)], { tone: "agent" });
  c.arrow([R(b1), [330, 269], [330, 243]], { tone: "data", head: false });
  c.arrow([R(pool), L(rr)], { tone: "data" });
  c.arrow([R(rr), L(fin)], { tone: "edge" });
  c.arrow([T(d1, 56), [302, 183], [766, 183], T(fin)], { tone: "agent", dash: "4 3", label: "dense list, weight 2", side: "above", at: 0.5 });
  c.arrow([R(fin), L(out)], { tone: "agent" });

  // measured
  const m = c.frame(8, 316, 984, 86, "Measured on 46 labelled questions", "neutral");
  const stats = [
    ["0.913", "Hit@1, as shipped"],
    ["0.947", "MRR@10, as shipped"],
    ["0.85", "MRR@10 with no embedding API"],
    ["0.57", "MRR@10, plain full-text (before)"],
    ["12", "configurations compared"],
  ];
  stats.forEach(([v, l], i) => {
    const x = 26 + i * 194;
    c.text(x, m.y + 52, v, { size: 22, weight: 700, color: c.tone("agent").line });
    c.text(x, m.y + 72, l, { size: 11, color: c.t.muted });
  });
  return c;
}

// 5. Human in the loop: the brief's example on a time line, read from its recorded trace ---------
const WHO = {
  red_crescent: "Red Crescent", traffic_police: "Traffic Police", civil_defense: "Civil Defense",
  traffic_management: "traffic management", environment_authority: "environment authority",
  coc_duty_officer: "duty officer",
};
const GATED = { diversion: "diversion", escalation: "escalation", drone_verification: "drone flight", public_advisory: "advisory" };

function hitl(theme) {
  const dir = join(ROOT, "docs", "evidence", "assignment_example");
  const tr = JSON.parse(readFileSync(join(dir, "trace.json"), "utf8")).sort((a, b) => Date.parse(a.at) - Date.parse(b.at));
  const iid = JSON.parse(readFileSync(join(dir, "report.json"), "utf8")).incident_id;
  const t0 = Date.parse(tr[0].at);
  const sec = (r) => (Date.parse(r.at) - t0) / 1000;
  const rec = (run, node, kind = "node_output") => tr.find((r) => r.run === run && r.node === node && r.kind === kind);
  const end = (run, node) => sec(rec(run, node));
  const sent = (run, node) => [...new Set(tr.filter((r) => r.run === run && r.node === node && r.kind === "message").map((r) => r.payload.recipient))];
  const pct = (run) => rec(run, "report").payload.output.report.confidence.percent;
  const run2 = tr.filter((r) => r.run === 2);
  const s2 = sec(run2[0]), e2 = end(2, "report");
  const card = end(1, "request_approval"), decided = sec(rec(1, "await_approval", "decision"));
  const gated = rec(1, "request_approval").payload.output.approval.request.actions.map((a) => GATED[a.kind] || a.kind.replace(/_/g, " "));
  const decision = rec(1, "await_approval", "decision").payload;

  const c = new Canvas(1000, 470, theme);
  const maxS = Math.ceil((e2 + 10) / 20) * 20;
  const x0 = 176, sx = (980 - x0) / maxS;
  const X = (s) => x0 + s * sx;
  const lanes = [
    ["source", "Alerts", "cctv"],
    ["agent", "Agents", "bot"],
    ["out", "Dispatched", "siren"],
    ["out", "Notified", "bell"],
    ["human", "Duty officer", "user-check"],
    ["physical", "Drone", "drone"],
  ];
  const LY = (i) => 40 + i * 58;
  lanes.forEach(([tone, name, icon], i) => {
    c.rect(8, LY(i), 984, 50, { fill: c.tone(tone).fill, stroke: "none", r: 8 });
    c.icon(icon, 20, LY(i) + 15, 20, c.tone(tone).line);
    c.text(48, LY(i) + 30, name, { size: 13, weight: 650 });
  });
  for (let s = 0; s <= maxS; s += 20) {
    c.rect(X(s), 34, 0.8, 58 * lanes.length, { fill: c.t.rule });
    c.text(X(s), 26, `${s} s`, { size: 10.5, color: c.t.muted, anchor: "middle" });
  }
  const bar = (lane, a, b, label, tone) => {
    const y = LY(lane) + 10, w = Math.max(4, (b - a) * sx);
    c.rect(X(a), y, w, 30, { fill: c.t.page, stroke: c.tone(tone).line, r: 6, width: 1.4 });
    const fit = [].concat(label).find((l) => l.length * 6.6 + 14 < w);
    if (fit) c.text(X(a) + 7, y + 20, fit, { size: 11, weight: 600, color: c.tone(tone).line });
  };
  const pin = (lane, s, label, tone) => {
    const y = LY(lane) + 25;
    c.top.push(`<circle cx="${X(s)}" cy="${y}" r="6" fill="${c.tone(tone).line}"/>`);
    if (label) c.text(X(s) + 11, y + 4, label, { size: 11, weight: 600, color: c.tone(tone).line, layer: "top" });
  };
  pin(0, 0, "camera congestion, smoke sensor, citizen report", "source");
  const steps = [
    [0, end(1, "perception"), ["perception", ""]],
    [end(1, "perception"), end(1, "investigation"), ["investigation", "inv."]],
    [end(1, "investigation"), end(1, "policy_check"), ["retrieve, plan, check", "plan"]],
    [end(1, "dispatch"), card, ["coordination", "coord."]],
  ];
  steps.forEach(([a, b, l]) => bar(1, a, b, l, "agent"));
  bar(1, s2, e2, ["run 2 with the drone's footage", "run 2"], "agent");
  pin(1, e2, `${pct(2)} %`, "agent");
  pin(2, end(1, "dispatch"), sent(1, "dispatch").map((r) => WHO[r] || r).join(", "), "out");
  pin(3, card, sent(1, "coordination").map((r) => WHO[r] || r).join(", "), "out");
  bar(4, card, decided, "", "human");
  c.text(X(card) - 9, LY(4) + 30, `card at ${pct(1)} %`, { size: 11, weight: 600, color: c.tone("human").line, anchor: "end" });
  c.text(X(decided) + 10, LY(4) + 30,
    `${decision.decision === "approve" ? "approves" : decision.decision} ${decision.actions === null ? "all" : "some"}: ${gated.join(", ")}`,
    { size: 11, weight: 600, color: c.tone("human").line });
  bar(5, decided, s2, "flight", "physical");
  pin(5, s2, "verdict joins the incident and starts run 2", "physical");

  const foot = LY(lanes.length) + 4;
  c.text(176, foot + 6, `Times from the recorded trace of ${iid} (the brief's example; the officer's click is scripted).`, { size: 11, color: c.t.muted });
  c.text(176, foot + 26, "If nobody answers: the escalation goes out at 3 minutes, flagged for review (KB-02 §5.3); diversions, advisories", { size: 11.5 });
  c.text(176, foot + 44, "and the drone wait for a person (KB-05 §4). Dispatch never waits (KB-02 §5.1).", { size: 11.5 });
  return c;
}

// 6. Deployment: one codebase, three places ------------------------------------------------------
function deployment(theme) {
  const c = new Canvas(1000, 470, theme);
  const cols = [
    ["Demo · this laptop", "neutral"],
    ["City data centre · sovereign", "agent"],
    ["Cloud pilot · GKE", "source"],
  ];
  const cw = 318;
  cols.forEach(([title, tone], i) => c.frame(8 + i * (cw + 15), 8, cw, 452, title, tone));
  const cx = (i) => 22 + i * (cw + 15);
  const w = cw - 28;
  const rows = [
    [
      ["cpu", "Edge node on Windows", "Core Ultra NPU, OpenVINO", "edge"],
      ["server", "Docker Desktop (WSL2)", "compose: api, worker, agents", "data"],
      ["database", "Postgres 17 + pgvector", "container, local volume", "data"],
      ["radio-tower", "Mosquitto", "container", "data"],
      ["brain", "Gemini API", "agents, embeddings", "agent"],
      ["layers", "Docker Desktop Kubernetes", "same Helm chart, tested", "data"],
      ["drone", "Tello EDU lab unit or replay", "indoors only, not the city's drone", "physical"],
    ],
    [
      ["cpu", "Edge boxes per junction", "Core Ultra; DL Streamer later", "edge"],
      ["layers", "Kubernetes on Xeon", "same images, Helm values", "data"],
      ["database", "Postgres HA", "Patroni / operator, backups", "data"],
      ["radio-tower", "MQTT cluster", "EMQX or HiveMQ, TLS, ACLs", "data"],
      ["brain", "Local model server", "OVMS or vLLM on Xeon / Arc", "agent"],
      ["shield-check", "Inside the city network", "no data leaves the country", "policy"],
      ["drone", "Docked drones, GACA-registered", "e.g. DJI Dock 2 + Matrice 3D", "physical"],
    ],
    [
      ["cpu", "Same edge boxes", "outbound TLS only", "edge"],
      ["cloud", "GKE Autopilot", "same Helm chart", "source"],
      ["database", "Cloud SQL for Postgres", "pgvector, HA, PITR", "data"],
      ["radio-tower", "MQTT broker on GKE", "EMQX, TLS, ACLs", "data"],
      ["brain", "Gemini on Vertex AI", "region per residency rules", "agent"],
      ["scan-eye", "Cloud Logging, Monitoring", "trace already in Postgres", "data"],
      ["drone", "The same drones and bridge", "flight limits stay on the edge", "physical"],
    ],
  ];
  rows.forEach((col, i) =>
    col.forEach(([icon, title, sub, tone], j) => c.box(cx(i), 40 + j * 58, w, 50, { icon, title, sub, tone })),
  );
  return c;
}

// 7. The edge pipeline -------------------------------------------------------------------------------
function edge(theme) {
  const c = new Canvas(1000, 300, theme);
  const ins = [
    c.box(12, 24, 150, 46, { icon: "cctv", title: "Pole camera", tone: "source" }),
    c.box(12, 80, 150, 46, { icon: "drone", title: "Drone video", tone: "physical" }),
    c.box(12, 136, 150, 46, { icon: "file-text", title: "Uploaded clip", tone: "source" }),
  ];
  const steps = [
    ["scan-eye", "Decode", ["OpenCV / FFmpeg", "frame skip if behind"], "edge"],
    ["cpu", "Detect", ["YOLO11s FP16", "NPU, 19–20 ms"], "edge"],
    ["git-branch", "Track", ["ByteTrack", "ids across frames"], "edge"],
    ["shield-check", "Rules", ["stopped, collision,", "congestion, people"], "policy"],
    ["send", "Publish", ["CityEvent, keyframes;", "outbox until stored"], "data"],
  ];
  const sb = steps.map(([icon, title, sub, tone], i) =>
    c.box(200 + i * 154, 66, i === 4 ? 160 : 140, 76, { icon, title, sub, tone, center: false }),
  );
  ins.forEach((b) => c.arrow([R(b), [184, b.y + 23], [184, 104], L(sb[0])], { tone: "source", width: 1.3, head: b === ins[1] }));
  sb.reduce((a, b) => (c.arrow([R(a), L(b)], { tone: "edge" }), b));
  // timing strip
  c.rect(200, 168, 774, 30, { fill: c.tone("edge").fill, stroke: c.tone("edge").line, r: 6 });
  c.text(212, 188, "36.6 FPS for the whole loop on one NPU (a 24 fps camera); the iGPU or CPU is one setting away", {
    size: 11.5, weight: 600, color: c.tone("edge").line,
  });
  // side paths
  const feed = c.box(200, 220, 230, 54, { icon: "map", title: "Live feed to the console", sub: "MJPEG, localhost only", tone: "data" });
  const brg = c.box(446, 220, 214, 54, { icon: "drone", title: "Drone bridge", sub: "60 s limit, land now, link loss", tone: "physical" });
  const mq = c.box(732, 220, 242, 54, { icon: "radio-tower", title: "MQTT 5", sub: "events up, commands and jobs down", tone: "data" });
  const dx = sb[0].x + sb[0].w / 2, px = sb[4].x + sb[4].w / 2;
  c.arrow([B(sb[0]), [dx, 168]], { tone: "data", head: false });
  c.arrow([[dx, 198], [dx, 220]], { tone: "data" });
  c.arrow([B(sb[4]), [px, 168]], { tone: "data", head: false });
  c.arrow([[px, 198], [px, 220]], { tone: "data" });
  c.arrow([L(mq), R(brg)], { tone: "physical", dash: "4 3", label: "commands", side: "above" });
  return c;
}

const DIAGRAMS = { context, agents, dataflow, rag, hitl, deployment, edge };

// ------------------------------------------------------------------------------------------------
mkdirSync(OUT, { recursive: true });
const wanted = process.argv.slice(2);
const names = wanted.length ? wanted : Object.keys(DIAGRAMS);
const browser = await chromium.launch({ channel: "msedge", headless: true });
const page = await browser.newPage({ deviceScaleFactor: 2 });
for (const name of names) {
  for (const theme of ["light", "dark"]) {
    const c = DIAGRAMS[name](theme);
    const suffix = theme === "dark" ? ".dark" : "";
    const svg = c.svg();
    writeFileSync(join(OUT, `${name}${suffix}.svg`), svg);
    await page.setViewportSize({ width: c.w, height: c.h });
    await page.setContent(`<html><body style="margin:0">${svg}</body></html>`);
    await page.locator("svg").screenshot({ path: join(OUT, `${name}${suffix}.png`) });
  }
  console.log("built", name);
}
await browser.close();
