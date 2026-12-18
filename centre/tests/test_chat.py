"""The operator assistant keeps only citations it actually retrieved in this turn."""

from cognicity import chat
from cognicity.rag import Passage


def passage(cid: str) -> Passage:
    return Passage(
        chunk_id=cid,
        doc_id=cid.split()[0],
        section=cid.split("§")[1],
        heading_path=f"{cid} heading",
        text=f"text of {cid}",
    )


class FakeLLM:
    def __init__(self, cite):
        self.cite, self.prompts = cite, []

    def tool_loop(self, *, purpose, system, prompt, tools, declarations, schema, max_steps, record):
        self.prompts.append(prompt)
        result = tools["search_policy"](["responders for a collision with smoke", "approval"])
        return schema(answer="Dispatch Civil Defense [KB-01 §4.3].", citations=self.cite), [
            {"tool": "search_policy", "args": {"queries": ["x"]}, "result": result}
        ]


def test_unretrieved_citations_are_dropped(monkeypatch):
    monkeypatch.setattr(
        chat.rag, "search_each", lambda qs, k_each: ([passage("KB-01 §4.3"), passage("KB-02 §5.2")], False)
    )
    monkeypatch.setattr(chat.rag, "get_chunks", lambda ids: [passage(i) for i in ids])
    monkeypatch.setattr(
        chat.db, "pool", lambda url: (_ for _ in ()).throw(RuntimeError("no db in unit tests"))
    )
    llm = FakeLLM(["KB-01 §4.3", "[KB-02 §5.2]", "KB-09 §1.1"])
    out = chat.answer("Who responds to a collision with smoke?", llm=llm)
    assert [c["id"] for c in out["citations"]] == ["KB-01 §4.3", "KB-02 §5.2"]
    assert out["dropped_citations"] == ["KB-09 §1.1"]
    assert out["tools"] == [{"tool": "search_policy", "args": {"queries": ["x"]}}]


def test_history_and_open_incident_reach_the_prompt(monkeypatch):
    monkeypatch.setattr(chat.rag, "search_each", lambda qs, k_each: ([], False))
    monkeypatch.setattr(chat.rag, "get_chunks", lambda ids: [])
    monkeypatch.setattr(chat.db, "pool", lambda url: (_ for _ in ()).throw(RuntimeError("no db")))
    llm = FakeLLM([])
    history = [
        chat.Turn(role="operator", text="What is open?"),
        chat.Turn(role="assistant", text="INC-1005."),
    ]
    chat.answer("And its severity?", history=history, incident_id="INC-1005", llm=llm)
    p = llm.prompts[0]
    assert "Operator: What is open?" in p and "Assistant: INC-1005." in p
    assert "INC-1005 open on the console" in p and p.endswith("Operator: And its severity?")


def test_read_clauses_counts_as_retrieved_and_reports_unknown_ids(monkeypatch):
    monkeypatch.setattr(chat.rag, "get_chunks", lambda ids: [passage(i) for i in ids if i.startswith("KB-0")])
    tools = chat.ChatTools()
    out = tools.read_clauses(["[KB-01 §4.1]", "KB-99 §1"])
    assert out[0]["id"] == "KB-01 §4.1" and out[-1]["not_found"] == ["KB-99 §1"]
    assert tools.seen == {"KB-01 §4.1"}


def test_get_incident_gives_the_report_fields_and_lets_the_plan_clauses_be_cited(monkeypatch):
    report = {
        "situation": "Two-car crash with smoke.",
        "outcome": [{"title": "Alerted at once", "items": ["Civil Defense (998)"]}],
        "severity_reasons": ["KB-02 §10.2: collision with fire or smoke"],
        "actions": [
            {
                "action": "Divert",
                "kind": "diversion",
                "responder": "traffic_management",
                "citations": ["KB-01 §10.2"],
            }
        ],
        "evidence": [
            {
                "source": "camera:cam-int-a-01",
                "event_type": "congestion",
                "relation": "consistent",
                "observation": "22 vehicles",
                "why": "queue behind the crash",
            }
        ],
        "supporting_sources": [{"chunk_id": "KB-01 §4.3", "section": "4.3", "excerpt": "Civil Defense..."}],
    }
    inc = {
        "incident_id": "INC-1",
        "status": "active",
        "location_name": "INT-A",
        "location_id": "INT-A",
        "incident_type": "multi_vehicle_collision",
        "severity": "High",
        "confidence": 0.91,
        "manual_review": False,
        "report": report,
        "events": [],
        "approval": None,
    }
    monkeypatch.setattr(chat.incidents, "detail", lambda iid: inc)
    monkeypatch.setattr(chat.drone, "overview", lambda n: {"missions": []})
    tools = chat.ChatTools()
    out = tools.get_incident("inc-1")
    assert out["situation"] == "Two-car crash with smoke." and out["why_this_severity"]
    assert (
        out["evidence"][0]["source"] == "camera:cam-int-a-01"
        and out["evidence"][0]["observation"] == "22 vehicles"
    )
    assert tools.seen == {"KB-01 §10.2", "KB-01 §4.3"}
