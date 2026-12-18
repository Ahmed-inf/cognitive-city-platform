"""The incident report: assembled by code from the workflow state (no LLM in this step).

Shape follows the assignment's example output: type, severity, confidence, actions,
supporting sources, plus what an auditor needs (KB-05 §8.1).
"""

from datetime import UTC, datetime

from cognicity.agents import policy, prompts, text

STATUS_TEXT = {
    "sent": "sent",
    "sent_earlier": "sent in an earlier run",
    "approved": "approved",
    "sent_after_approval": "sent after approval",
    "sent_on_timeout": "sent when nobody decided in time (KB-02 §5.3)",
    "approved_on_timeout": "proceeded on approval timeout (KB-02 §5.3)",
    "awaiting_human": "waiting for the duty officer (KB-05 §4)",
    "rejected": "rejected by the duty officer",
    "drafted": "drafted, waiting for approval",
    "approved_earlier": "approved in an earlier run; not sent again",
}


GATED_LABEL = {
    "escalation": "escalation broadcast",
    "diversion": "diversion",
    "public_advisory": "public advisory",
    "drone_verification": "drone verification",
    "reclassification": "reclassification",
}


def outcome(actions: list[dict], stood_down: list[str] = ()) -> str:
    """What was actually done, from the action statuses (written by code, so it is never stale)."""
    return " ".join(f"{p['title']}: {', '.join(p['items'])}." for p in outcome_parts(actions, stood_down))


def outcome_parts(actions: list[dict], stood_down: list[str] = ()) -> list[dict]:
    """The same, as [{title, items}] for the console. `stood_down`: agencies alerted earlier and
    stood down after a confirmed reclassification (KB-04 §8.1)."""

    def label(a: dict) -> str:
        return GATED_LABEL.get(a["kind"]) or text.responder_en(a["responder"])

    def names(states: tuple[str, ...], kinds: tuple[str, ...] | None = None) -> list[str]:
        return list(
            dict.fromkeys(
                label(a) for a in actions if a["status"] in states and (kinds is None or a["kind"] in kinds)
            )
        )

    parts = []
    for title, items in (
        ("Alerted at once", names(("sent", "sent_earlier"), ("dispatch",))),
        ("Notified", names(("sent", "sent_earlier"), ("notify", "other"))),
        ("Sent after the duty officer's decision", names(("sent_after_approval",))),
        ("Sent when nobody decided in time (KB-02 §5.3)", names(("sent_on_timeout",))),
        ("Approved, but the drone could not fly", names(("not_flown",))),
        ("Approved in an earlier run", names(("approved_earlier",))),
        ("Waiting for the duty officer", names(("awaiting_human", "drafted"))),
        ("Rejected", names(("rejected",))),
        ("Stood down (KB-04 §8.1)", list(dict.fromkeys(text.responder_en(r) for r in stood_down))),
    ):
        if items:
            parts.append({"title": title, "items": items})
    return parts


def build_report(state: dict, stats: dict) -> dict:
    plan, inc, c = state["plan"], state["incident"], state["confidence"]
    status = state.get("action_status") or {}
    passages = {p["chunk_id"]: p for p in state["passages"]}
    obs = {o["event_id"]: o for o in state["observations"]}
    rel = {e["event_id"]: e for e in state["findings"]["evidence"]}

    actions = []
    cited: list[str] = []
    for i, a in enumerate(plan["actions"]):
        st = status.get(str(i)) or ("awaiting_human" if policy.is_gated(a) else "sent")
        actions.append(
            {
                "action": a["action"],
                "kind": a["kind"],
                "responder": a["responder"],
                "priority": a["priority"],
                "status": st,
                "needs_approval": policy.is_gated(a),
                "citations": a["citations"],
                **({"added_by": a["added_by"]} if a.get("added_by") else {}),
            }
        )
        cited += a["citations"]
    cited += [r.split(":")[0] for r in state["floor"]["reasons"]]
    sources = [
        {
            "chunk_id": cid,
            "document": passages[cid]["heading_path"].split(" > ")[0],
            "section": passages[cid]["heading_path"],
            "excerpt": passages[cid]["text"][:240],
        }
        for cid in dict.fromkeys(cited)
        if cid in passages
    ]
    evidence = [
        {
            "event_id": ev["event_id"],
            "time": prompts.local(ev["timestamp"]),
            "source": f"{ev['source_type']}:{ev['source_id']}",
            "event_type": ev["event_type"],
            "read_by": obs[ev["event_id"]]["method"],
            "observation": obs[ev["event_id"]]["summary"],
            "relation": rel.get(ev["event_id"], {}).get("relation", "not used"),
            "why": rel.get(ev["event_id"], {}).get("why", ""),
        }
        for ev in state["events"]
    ]
    coord = state.get("coordination") or {}
    approval = state.get("approval") or {}
    messages = state.get("messages") or []
    stood_down = [m["recipient"] for m in messages if m["channel"] == "stand_down"]
    return {
        "incident_id": state["incident_id"],
        "run": state["run"],
        "generated_at": datetime.now(UTC).isoformat(),
        "location": {
            "id": inc["location_id"],
            "name": inc["location_name"],
            "lat": inc["lat"],
            "lon": inc["lon"],
        },
        "incident_type": plan["incident_type"],
        "incident_label": text.type_en(plan["incident_type"]),
        "severity": plan["severity"],
        "severity_minimum": state["floor"]["severity"],
        "severity_reasons": state["floor"]["reasons"]
        + ([f"Planner: {plan['severity_reason']}"] if plan.get("severity_reason") else [])
        + (
            [
                (
                    f"Held at {plan['severity']}: the analysis proposes "
                    f"{plan['proposed']['incident_type'].replace('_', ' ')} ({plan['proposed']['severity']}), "
                    "and a downgrade needs the duty officer (KB-05 §4.4, KB-02 §13.1)"
                )
            ]
            if plan.get("proposed") and plan["proposed"]["severity"] != plan["severity"]
            else []
        )
        + (
            [f"Set by the duty officer: {plan['severity_set_by_officer']}"]
            if plan.get("severity_set_by_officer")
            else []
        ),
        "confidence": {
            "percent": c["percent"],
            "band": c["band"],
            "method": c["method"],
            "contributions": c["contributions"],
        },
        "summary": f"{plan['summary']} {outcome(actions, stood_down)}".strip(),
        "situation": plan["summary"],
        "outcome": outcome_parts(actions, stood_down),
        "hypothesis": {
            "most_likely": state["findings"]["hypothesis"],
            "alternative": state["findings"].get("alternative"),
            "open_questions": state["findings"].get("open_questions", []),
        },
        "related_incidents": state["findings"].get("related", []),
        "evidence": evidence,
        "investigation_tool_calls": [
            {"tool": t["tool"], "args": t["args"]} for t in state.get("tool_log") or []
        ],
        "actions": actions,
        "messages": messages,
        "held_drafts": [
            {**dft, "reason": STATUS_TEXT.get(status.get(str(dft["action_index"][0]), ""), "not approved")}
            for dft in coord.get("drafts", [])
            if not all(
                status.get(str(i)) in ("sent_after_approval", "sent_on_timeout") for i in dft["action_index"]
            )
        ],
        "public_advisory": coord.get("advisory") if coord.get("advisory_published") else None,
        "vms": coord.get("vms") if coord.get("vms_published") else None,
        "unpublished_advisory": coord.get("advisory") if not coord.get("advisory_published") else None,
        "approval": {k: v for k, v in approval.items() if k != "request"} or None,
        "supporting_sources": sources,
        "policy_check": {
            "attempts": state.get("attempts", 1),
            "issues": (state.get("check") or {}).get("issues", []) + coord.get("issues", []),
            "severity_raised_to_minimum": (state.get("check") or {}).get("raised_by_rule", False),
        },
        "manual_review": bool(state.get("manual_review")) or bool(state.get("degraded")),
        "degraded": state.get("degraded") or [],
        "llm": stats,
    }


def to_markdown(r: dict) -> str:
    c = r["confidence"]
    out = [
        f"# {r['incident_id']}: {r['incident_label']}",
        "",
        f"**Location:** {r['location']['name']}  ",
        f"**Severity:** {r['severity']}"
        + (f" (rule minimum {r['severity_minimum']})" if r["severity_minimum"] != r["severity"] else "")
        + "  ",
        f"**Confidence:** {c['percent']}% ({c['band']})  ",
        f"**Status:** {'MANUAL REVIEW REQUIRED' if r['manual_review'] else 'active'}",
        "",
        r["summary"],
        "",
        "## Why this severity",
        *[f"- {x}" for x in r["severity_reasons"]],
        "",
        "## Evidence",
        "| Time (AST) | Source | Read by | Observation | Relation |",
        "|---|---|---|---|---|",
        *[
            f"| {e['time']} | {e['source']} | {e['read_by']} | {e['observation'][:110]} | {e['relation']} |"
            for e in r["evidence"]
        ],
        "",
        f"Confidence {c['percent']}%: {c['method']}. Contributions (log-odds): "
        + ", ".join(f"{x['source']} {x['relation']} {x['delta_logit']:+.2f}" for x in c["contributions"]),
        "",
    ]
    if r.get("related_incidents"):
        out += [
            "## Linked incidents",
            *[
                f"- **{x['incident_id']}** ({x['link'].replace('_', ' ')}): {x['why']}"
                for x in r["related_incidents"]
            ],
            "",
        ]
    if r["investigation_tool_calls"]:
        out += [
            "Investigation tools used: " + ", ".join(t["tool"] for t in r["investigation_tool_calls"]),
            "",
        ]
    out += [
        "## Recommended actions",
        "| # | Action | Responder | Status | Policy |",
        "|---|---|---|---|---|",
        *[
            f"| {i} | {a['action']} | {text.responder_en(a['responder'])} | {STATUS_TEXT.get(a['status'], a['status'])} "
            f"| {', '.join(a['citations'])} |"
            for i, a in enumerate(r["actions"], start=1)
        ],
        "",
    ]
    if r["approval"]:
        a = r["approval"]
        out += [
            "## Duty officer decision",
            f"{a.get('decision')} by {a.get('officer', '-')}" + (f": {a['note']}" if a.get("note") else ""),
            *(
                [f"Drone flight {a['flight']['mission_id']} launched by this approval (KB-03 §10.4)."]
                if (a.get("flight") or {}).get("mission_id")
                else [f"Drone not flown: {a['flight']['error']}."]
                if (a.get("flight") or {}).get("error")
                else []
            ),
            "",
        ]
    if r["messages"]:
        out += ["## Messages sent"]
        for m in r["messages"]:
            out += [
                f"**{text.responder_en(m['recipient'])}** ({m['mode']}, {m['channel']})",
                "",
                f"> {m['message_ar']}",
                ">",
                f"> {m['message_en']}",
                "",
            ]
    if r.get("held_drafts"):
        out += ["## Drafts not sent"]
        out += [
            f"- {text.responder_en(h['recipient'])} ({h['channel']}): {h['reason']}" for h in r["held_drafts"]
        ]
        out += [""]
    if r["public_advisory"]:
        out += [
            "## Public advisory",
            r["public_advisory"]["ar"] or "",
            "",
            r["public_advisory"]["en"] or "",
            "",
        ]
    if r["vms"]:
        out += ["## VMS", "```", *r["vms"]["ar"], "", *r["vms"]["en"], "```", ""]
    out += [
        "## Supporting sources",
        *[
            f'- **{s["chunk_id"]}** {s["section"]}: "{s["excerpt"][:160]}..."'
            for s in r["supporting_sources"]
        ],
        "",
    ]
    if r["policy_check"]["issues"] or r["degraded"]:
        out += ["## Review notes", *[f"- {x}" for x in r["policy_check"]["issues"] + r["degraded"]], ""]
    llm = r["llm"]
    if llm:
        out.append(
            f"_Language model: {llm.get('calls', 0)} calls ({llm.get('failed', 0)} failed), "
            f"{llm.get('seconds', 0)} s in total, models {', '.join(llm.get('models', []))}; "
            f"policy check passed on attempt {r['policy_check']['attempts']}._"
        )
    return "\n".join(out)
