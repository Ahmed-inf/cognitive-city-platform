// Types and calls for the operations-centre API (centre/cognicity/api.py).

export type Severity = "Low" | "Medium" | "High" | "Critical";

export interface IncidentRow {
  incident_id: string;
  status: string;
  created_at: string;
  updated_at: string;
  location_id: string | null;
  location_name: string | null;
  incident_type: string | null;
  severity: Severity | null;
  confidence: number | null;
  manual_review: boolean;
  current_run: number;
  events: number;
  lat: number;
  lon: number;
}

export interface CityEvent {
  event_id: string;
  source_type: string;
  source_id: string;
  event_type: string;
  timestamp: string;
  location: { lat: number; lon: number };
  location_id?: string | null;
  location_name?: string | null;
  confidence: number;
  description?: string | null;
  payload?: Record<string, unknown>;
  media?: { keyframes: string[]; clip_uri?: string | null; video_offset_s?: number | null } | null;
}

export interface Alert extends CityEvent {
  incident_id: string | null;
  incident_status: string | null;
}

export interface Action {
  kind: string;
  action: string;
  status?: string;
  priority?: string;
  citations: string[];
  responder?: string;
  needs_approval?: boolean;
  index?: number;
}

export interface Evidence {
  event_id: string;
  source: string;
  event_type: string;
  observation: string;
  relation: string;
  read_by: string;
  why: string;
  time: string;
}

export interface Report {
  incident_id: string;
  run: number;
  draft?: boolean; // written when approval was requested; replaced once the officer decides
  incident_type: string;
  incident_label: string;
  severity: Severity;
  severity_reasons: string[];
  confidence: { percent: number; band: string; method: string; contributions: { source: string; method: string; relation: string; reliability: number; delta_logit: number; why?: string }[] };
  summary: string;
  situation?: string; // the assessment alone; `outcome` says what was done
  outcome?: { title: string; items: string[] }[];
  hypothesis?: { most_likely: string; alternative: string | null; open_questions: string[] };
  actions: Action[];
  evidence: Evidence[];
  supporting_sources: { chunk_id: string; section: string; excerpt: string; document?: string }[];
  related_incidents: { incident_id: string; link: string; why: string }[];
  messages: { recipient: string; channel: string; mode: string; message_en: string; sent_at: string | null }[];
  vms?: { en: string[]; ar: string[] };
  public_advisory?: { en?: string; ar?: string } | null;
  approval?: { decision: string; officer: string; note: string; decided_at: string } | null;
  degraded: string[];
  manual_review: boolean;
  llm: { calls: number; failed: number; models: string[]; seconds: number };
  policy_check?: { issues: string[]; attempts: number };
}

export interface ApprovalRequest {
  run: number;
  summary: string;
  severity: Severity;
  confidence: number;
  band: string;
  actions: Action[];
  drafts: { recipient: string; message_en: string }[];
  advisory?: { en?: string; ar?: string } | null;
  vms?: { en: string[]; ar: string[] };
  timeout_s: number;
  on_timeout: string;
  requested_at: string;
}

export interface IncidentDetail extends Omit<IncidentRow, "events"> {
  approval: ApprovalRequest | null;
  report: Report | null;
  events: CityEvent[];
}

export interface TraceRow {
  id: number;
  run: number;
  node: string;
  kind: string;
  payload: any;
  at: string;
}

export interface Mission {
  mission_id: string;
  drone_id: string;
  incident_id: string | null;
  location_name: string | null;
  lat: number;
  lon: number;
  requested_by: string;
  requested_at: string;
  state: string;
  mode: string | null;
  took_off_at: string | null;
  landed_at: string | null;
  verdict_event_id: string | null;
  abort_reason: string | null;
  status: { aircraft?: string; battery?: number; height_cm?: number; flight_s?: number; feed_url?: string; message?: string };
}

export interface Drone {
  drone_id: string;
  state: string;
  status: { mode?: string; battery?: number; message?: string; feed_url?: string };
  updated_at: string | null;
}

export interface UploadJob {
  job_id: string;
  camera_id: string;
  file_name: string;
  state: string;
  progress: number;
  requested_by: string | null;
  created_at: string;
  status: { feed_url?: string; clip_uri?: string; error?: string; summary?: { events?: { event_type: string; description: string; t: number }[]; pipeline_fps?: number; device?: string; frames?: number } };
}

export interface City {
  city: string;
  center: { lat: number; lon: number };
  locations: Record<string, { name: string; name_ar?: string; lat: number; lon: number; district?: string }>;
  cameras: { id: string; name: string; location: string; kind: string; upload_profile?: boolean; location_name?: string }[];
  sensors: { id: string; location: string; metrics: string[] }[];
  facilities: { id: string; type: string; name: string; lat: number; lon: number }[];
  drone: { id: string; name: string; home: string };
}

export interface ChatTurn {
  role: "operator" | "assistant";
  text: string;
  citations?: { id: string; heading: string; text: string }[];
  dropped?: string[];
  tools?: { tool: string; args: Record<string, unknown> }[];
  meta?: string;
}

export const SEV_COLOR: Record<string, string> = {
  Low: "#64748b",
  Medium: "#d4a017",
  High: "#e8590c",
  Critical: "#e03131",
};

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(path, init);
  if (!r.ok) {
    let msg = `${r.status} ${r.statusText}`;
    try {
      const body = await r.json();
      if (body?.detail) msg = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch {
      /* not JSON */
    }
    throw new Error(msg);
  }
  return r.json();
}

const post = <T,>(path: string, body: unknown) =>
  call<T>(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });

export const api = {
  city: () => call<City>("/api/city"),
  incidents: () => call<IncidentRow[]>("/api/incidents?limit=60"),
  incident: (id: string) => call<IncidentDetail>(`/api/incidents/${id}`),
  trace: (id: string) => call<TraceRow[]>(`/api/incidents/${id}/trace`),
  alerts: () => call<Alert[]>("/api/alerts?limit=60"),
  decide: (id: string, body: { decision: string; officer: string; note: string; actions?: number[] | null }) =>
    post<{ run: number; flight: (Partial<Mission> & { error?: string }) | null }>(`/api/incidents/${id}/decision`, body),
  drone: () => call<{ drones: Drone[]; missions: Mission[] }>("/api/drone"),
  requestDrone: (incident_id: string, operator: string) => post<Mission>("/api/drone/missions", { incident_id, operator }),
  land: (operator: string) => post<{ sent: boolean }>("/api/drone/land", { operator }),
  uploads: () => call<UploadJob[]>("/api/uploads"),
  profiles: () => call<City["cameras"]>("/api/uploads/profiles"),
  upload: (file: File, camera_id: string, operator: string) => {
    const f = new FormData();
    f.append("file", file);
    f.append("camera_id", camera_id);
    f.append("operator", operator);
    return call<UploadJob>("/api/uploads", { method: "POST", body: f });
  },
  scenarios: () => call<{ id: string; name: string; location: string; about: string; events: number }[]>("/api/scenarios"),
  runScenario: (id: string, pace: number) => post<{ events: number }>(`/api/scenarios/${id}/run`, { pace }),
  reset: () => post<{ archived: number }>("/api/demo/reset", {}),
  chat: (question: string, history: ChatTurn[], incident_id: string | null, operator: string) =>
    post<{ answer: string; citations: ChatTurn["citations"]; dropped_citations: string[]; tools: ChatTurn["tools"]; model: string; ms: number; llm_calls: number }>(
      "/api/chat",
      { question, history: history.map((h) => ({ role: h.role, text: h.text })), incident_id, operator },
    ),
};

export const label = (s: string | null | undefined) => (s ? s.replace(/_/g, " ") : "");

/** Plain words for the console instead of internal ids. */
const WORDS: Record<string, string> = {
  rule: "edge rule",
  llm_text: "AI read the text",
  llm_vision: "AI looked at the frames",
  reading: "looked up",
  red_crescent: "Saudi Red Crescent",
  civil_defense: "Civil Defense",
  traffic_police: "Traffic Police",
  traffic_management: "Traffic Management Centre",
  environment_authority: "Environment authority",
  coc_duty_officer: "COC duty officer",
  drone_unit: "Drone unit",
  immediate: "sent at once",
  automatic: "sent automatically",
  after_approval: "sent after approval",
  on_timeout: "sent on approval timeout",
  not_observed: "not observed",
};
export const words = (s: string | null | undefined) => (s ? WORDS[s] ?? label(s) : "");
export const time = (iso: string | null | undefined) =>
  iso ? new Date(iso).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" }) : "--";
export const ago = (iso: string | null | undefined) => {
  if (!iso) return "--";
  const s = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
  if (s < 60) return `${Math.round(s)} s ago`;
  if (s < 3600) return `${Math.round(s / 60)} min ago`;
  return `${Math.round(s / 3600)} h ago`;
};
