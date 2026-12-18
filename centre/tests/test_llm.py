"""The Gemini client's failure layers, with a stub in place of the API: schema repair, fallback."""

from types import SimpleNamespace

import pytest
from pydantic import BaseModel

from cognicity.llm import Gemini, LLMError


class Answer(BaseModel):
    kind: str
    count: int


def reply(text: str):
    return SimpleNamespace(text=text, usage_metadata=None)


def client(script: dict[str, list]):
    """script: model -> replies in order; an Exception item is raised instead of returned."""
    calls = []

    def generate_content(*, model, contents, config):
        calls.append((model, len(contents)))
        item = script[model].pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    return SimpleNamespace(models=SimpleNamespace(generate_content=generate_content)), calls


def gemini(script):
    g = Gemini.__new__(Gemini)  # no network, no key: only the parts structured() uses
    g.client, calls = client(script)
    g.models, g.thinking, g._cool = ["primary", "fallback"], None, {}
    g._lock = __import__("threading").Lock()
    return g, calls


def test_schema_error_gets_one_repair_turn_on_the_same_model():
    g, calls = gemini(
        {"primary": [reply('{"kind": "mvc", "count": "two"}'), reply('{"kind": "mvc", "count": 2}')]}
    )
    log = []
    out = g.structured(purpose="plan", system="s", prompt="p", schema=Answer, record=log.append)
    assert out == Answer(kind="mvc", count=2)
    assert calls == [("primary", 1), ("primary", 3)]  # the repair sees the question, its answer, the errors
    assert [c.purpose for c in log] == ["plan", "plan:repair"] and "count" in log[0].error


def test_failed_repair_moves_on_to_the_fallback_model():
    g, calls = gemini(
        {"primary": [reply("{}"), reply("{}")], "fallback": [reply('{"kind": "fire", "count": 1}')]}
    )
    assert g.structured(purpose="plan", system="s", prompt="p", schema=Answer).kind == "fire"
    assert [m for m, _ in calls] == ["primary", "primary", "fallback"]


def test_api_errors_are_not_repaired_and_raise_when_all_models_fail():
    g, calls = gemini(
        {"primary": [RuntimeError("503 UNAVAILABLE")], "fallback": [RuntimeError("503 UNAVAILABLE")]}
    )
    with pytest.raises(LLMError):
        g.structured(purpose="plan", system="s", prompt="p", schema=Answer)
    assert [m for m, _ in calls] == ["primary", "fallback"]
