"""Operator assistant: questions about policy and live incidents, answered with citations.

Same building blocks as the incident agents, nothing new to trust:
  - the knowledge-base search the planner uses (BM25 + vectors + reranker),
  - read-only views of incidents, events and the drone (the same queries as the API),
  - the manual tool loop of llm.py (each call is logged; at most 4 tool calls per answer).

It never acts: dispatch, approval, drone launch and uploads stay buttons a person presses
(KB-05 4.x). Citations are checked in code: a clause the model cites but did not retrieve in
this turn is dropped, and the operator sees that it was dropped.

Stateless on the server: the browser sends the recent conversation with each question, so
any API replica can answer. Every turn is stored in chat_turns for audit (KB-05 8.1).
"""

import json
import logging
import time
from datetime import UTC, datetime, timedelta
from functools import lru_cache

from google.genai import types
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

from cognicity import db, drone, incidents, rag
from cognicity.config import get_settings
from cognicity.llm import Gemini, LLMCall, LLMError

log = logging.getLogger("centre.chat")

SYSTEM = """You are the assistant on the operator console of the Riyadh city operations centre.
You answer questions from operators about operating procedures and about the incidents, events
and drone on the console right now.

Rules:
- Facts come only from your tools. Use search_policy for any question about procedure, thresholds,
  responders, approvals or limits, and the incident tools for anything about what is happening.
- When a clause refers to another clause ("as in section 4.1"), read that one with read_clauses
  instead of searching for its number.
- Cite every procedural statement with the clause id in square brackets exactly as the tool gave
  it, e.g. [KB-01 §4.3]. List the clause ids you relied on in `citations`.
- If the documents do not cover the question, say so plainly. Never invent a clause, a number,
  an incident or an event.
- You cannot act. If the operator wants something done (dispatch, approve, launch the drone,
  upload a video), tell them which console action does it; never claim you did it.
- Keep answers short and practical: a direct answer first, then the key points. Plain English
  unless the operator writes in Arabic, then answer in Arabic."""


class ChatAnswer(BaseModel):
    answer: str = Field(description="The reply to the operator, with clause ids in square brackets")
    citations: list[str] = Field(default_factory=list, description="Clause ids from search_policy used")


class Turn(BaseModel):
    role: str = Field(pattern="^(operator|assistant)$")
    text: str = Field(max_length=4000)


DECLARATIONS = [
    types.FunctionDeclaration(
        name="search_policy",
        description="Search the operating procedures (KB-01 to KB-05) and return the most relevant clauses "
        "with their ids. Give one query per topic of the question (1 to 3), in specific wording, e.g. "
        "['mandatory responders for a collision with smoke', 'actions that require duty officer approval'].",
        parameters_json_schema={
            "type": "object",
            "properties": {
                "queries": {"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": 3}
            },
            "required": ["queries"],
        },
    ),
    types.FunctionDeclaration(
        name="read_clauses",
        description="Read specific clauses by id, e.g. ['KB-01 §4.1', 'KB-05 §4.2'], typically ones that a "
        "clause you already have refers to.",
        parameters_json_schema={
            "type": "object",
            "properties": {
                "ids": {"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": 5}
            },
            "required": ["ids"],
        },
    ),
    types.FunctionDeclaration(
        name="list_incidents",
        description="Incidents on the console: id, type, severity, confidence, status, location.",
        parameters_json_schema={
            "type": "object",
            "properties": {
                "include_closed": {"type": "boolean", "default": False},
            },
        },
    ),
    types.FunctionDeclaration(
        name="get_incident",
        description="One incident in detail: assessment, recommended actions with their policy sources, "
        "evidence, approval state and drone flights.",
        parameters_json_schema={
            "type": "object",
            "properties": {"incident_id": {"type": "string", "description": "e.g. INC-1005"}},
            "required": ["incident_id"],
        },
    ),
    types.FunctionDeclaration(
        name="recent_events",
        description="Recent alerts from cameras, sensors, 911, citizens and drones (newest first).",
        parameters_json_schema={
            "type": "object",
            "properties": {"minutes": {"type": "integer", "default": 60}},
        },
    ),
    types.FunctionDeclaration(
        name="drone_status",
        description="The drone's current state and its recent verification flights.",
        parameters_json_schema={"type": "object", "properties": {}},
    ),
]

CLOSED = ("closed", "archived", "rejected")


class ChatTools:
    def __init__(self):
        self.seen: set[str] = set()  # clause ids retrieved in this turn

    def functions(self) -> dict:
        return {
            "search_policy": self.search_policy,
            "read_clauses": self.read_clauses,
            "list_incidents": self.list_incidents,
            "get_incident": self.get_incident,
            "recent_events": self.recent_events,
            "drone_status": self.drone_status,
        }

    def search_policy(self, queries: list[str] | str) -> list[dict] | dict:
        qs = [str(q)[:300] for q in ([queries] if isinstance(queries, str) else queries)][:3]
        if not qs:
            return {"error": "give at least one query"}
        # the best clauses for each topic, so a two-part question gets both parts
        passages, _degraded = rag.search_each(qs, k_each=4 if len(qs) == 1 else 3)
        self.seen.update(p.chunk_id for p in passages)
        if not passages:
            return {"result": "no matching clauses"}
        return [{"id": p.chunk_id, "heading": p.heading_path, "text": p.text[:1200]} for p in passages]

    def read_clauses(self, ids: list[str] | str) -> list[dict] | dict:
        wanted = [str(i).strip().strip("[]") for i in ([ids] if isinstance(ids, str) else ids)][:5]
        found = rag.get_chunks(wanted)
        self.seen.update(p.chunk_id for p in found)
        missing = sorted(set(wanted) - {p.chunk_id for p in found})
        out: list[dict] = [
            {"id": p.chunk_id, "heading": p.heading_path, "text": p.text[:1500]} for p in found
        ]
        if missing:
            out.append({"not_found": missing, "hint": "ids look like 'KB-01 §4.1'"})
        return out

    def list_incidents(self, include_closed: bool = False) -> list[dict] | dict:
        rows = incidents.list_incidents(50)
        out = [
            {
                "incident_id": r["incident_id"],
                "type": r["incident_type"],
                "severity": r["severity"],
                "confidence": r["confidence"],
                "status": r["status"],
                "location": r["location_name"] or r["location_id"],
                "events": r["events"],
                "updated": r["updated_at"].isoformat(timespec="seconds"),
            }
            for r in rows
            if include_closed or r["status"] not in CLOSED
        ]
        return out or {"result": "no open incidents"}

    def get_incident(self, incident_id: str) -> dict:
        try:
            inc = incidents.detail(str(incident_id).strip().upper())
        except KeyError:
            return {"error": f"no incident {incident_id}"}
        rep = inc.get("report") or {}
        missions = [m for m in drone.overview(50)["missions"] if m["incident_id"] == inc["incident_id"]]
        # the plan's clauses were checked against retrieved text when the plan was made, so the
        # assistant may cite them too
        self.seen.update(c for a in rep.get("actions", []) for c in a.get("citations", []))
        self.seen.update(s["chunk_id"] for s in rep.get("supporting_sources", []))
        return {
            "incident_id": inc["incident_id"],
            "status": inc["status"],
            "location": inc["location_name"] or inc["location_id"],
            "type": inc["incident_type"],
            "severity": inc["severity"],
            "confidence": inc["confidence"],
            "manual_review": inc["manual_review"],
            "draft_assessment": bool(rep.get("draft")),
            "situation": rep.get("situation") or rep.get("summary"),
            "done_so_far": rep.get("outcome"),
            "why_this_severity": rep.get("severity_reasons", []),
            "hypothesis": rep.get("hypothesis"),
            "actions": [
                {
                    k: a.get(k)
                    for k in ("action", "kind", "responder", "status", "needs_approval", "citations")
                }
                for a in rep.get("actions", [])
            ],
            "related_incidents": rep.get("related_incidents", []),
            "evidence": [
                {k: e.get(k) for k in ("source", "event_type", "relation", "observation", "why")}
                for e in rep.get("evidence", [])
            ]
            or [
                {
                    "source": f"{e['source_type']}:{e['source_id']}",
                    "event_type": e["event_type"],
                    "description": e.get("description"),
                }
                for e in inc["events"]
            ],
            "supporting_sources": [
                {"id": s["chunk_id"], "section": s["section"], "excerpt": s["excerpt"]}
                for s in rep.get("supporting_sources", [])
            ],
            "waiting_for_approval": inc["approval"] if inc["status"] == "awaiting_approval" else None,
            "drone_flights": [
                {
                    k: m[k]
                    for k in (
                        "mission_id",
                        "state",
                        "mode",
                        "requested_by",
                        "abort_reason",
                        "verdict_event_id",
                    )
                }
                for m in missions
            ],
        }

    def recent_events(self, minutes: int = 60) -> list[dict] | dict:
        minutes = max(1, min(int(minutes), 24 * 60))
        since = datetime.now(UTC) - timedelta(minutes=minutes)
        rows = [
            e
            for e in db.recent_events(get_settings().database_url, 40, triggers_only=True)
            if datetime.fromisoformat(e["timestamp"]) >= since
        ]
        out = [
            {
                "time": e["timestamp"][:19],
                "source": f"{e['source_type']}:{e['source_id']}",
                "type": e["event_type"],
                "location": e.get("location_name") or e.get("location_id"),
                "description": (e.get("description") or "")[:240],
            }
            for e in rows[:25]
        ]
        return out or {"result": f"no alerts in the last {minutes} minutes"}

    def drone_status(self) -> dict:
        o = drone.overview(5)
        return {
            "drones": [{"drone_id": d["drone_id"], "state": d["state"]} for d in o["drones"]],
            "recent_flights": [
                {
                    k: m[k]
                    for k in ("mission_id", "incident_id", "state", "mode", "requested_by", "abort_reason")
                }
                for m in o["missions"]
            ],
        }


@lru_cache
def get_chat_llm() -> Gemini:
    s = get_settings()
    return Gemini(
        s.gemini_api_key,
        s.chat_model,
        s.llm_model if s.llm_model != s.chat_model else s.llm_fallback_model,
        s.embed_model,
        s.embed_dim,
        "",
        s.llm_timeout_s,
    )


def _prompt(history: list[Turn], question: str, incident_id: str | None) -> str:
    lines = []
    if history:
        lines.append("Conversation so far:")
        for t in history[-8:]:
            lines.append(f"{'Operator' if t.role == 'operator' else 'Assistant'}: {t.text}")
        lines.append("")
    if incident_id:
        lines.append(f"The operator has {incident_id} open on the console.")
    lines.append(f"Operator: {question}")
    return "\n".join(lines)


def answer(
    question: str,
    history: list[Turn] | None = None,
    incident_id: str | None = None,
    operator: str | None = None,
    llm: Gemini | None = None,
) -> dict:
    t0 = time.perf_counter()
    tools = ChatTools()
    calls: list[LLMCall] = []
    try:
        out, tool_log = (llm or get_chat_llm()).tool_loop(
            purpose="chat",
            system=SYSTEM,
            prompt=_prompt(history or [], question, incident_id),
            tools=tools.functions(),
            declarations=DECLARATIONS,
            schema=ChatAnswer,
            max_steps=4,
            record=calls.append,
        )
    except LLMError as e:
        log.warning("chat unavailable: %s", e)
        raise
    cited = list(dict.fromkeys(c.strip().strip("[]") for c in out.citations))
    kept = [c for c in cited if c in tools.seen]
    dropped = [c for c in cited if c not in tools.seen]
    sources = {p.chunk_id: p for p in rag.get_chunks(kept)} if kept else {}
    result = {
        "answer": out.answer,
        "citations": [
            {"id": c, "heading": sources[c].heading_path, "text": sources[c].text}
            for c in kept
            if c in sources
        ],
        "dropped_citations": dropped,
        "tools": [{"tool": t["tool"], "args": t["args"]} for t in tool_log],
        "model": next((c.model for c in reversed(calls) if c.ok), None),
        "llm_calls": len(calls),
        "ms": int((time.perf_counter() - t0) * 1000),
    }
    try:
        with db.pool(get_settings().database_url).connection() as conn:
            conn.execute(
                """INSERT INTO chat_turns (operator, incident_id, question, answer, citations, tools, model, ms)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
                (
                    operator,
                    incident_id,
                    question,
                    out.answer,
                    Jsonb(kept),
                    Jsonb(json.loads(json.dumps(tool_log, default=str))),
                    result["model"],
                    result["ms"],
                ),
            )
    except Exception:
        log.exception("could not store the chat turn")
    return result
