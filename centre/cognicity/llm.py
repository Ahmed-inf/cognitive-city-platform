"""Gemini client: structured output, a bounded tool loop, and embeddings.

Every call returns a typed object (validated against a Pydantic schema), is timed, and
is reported to a `record` callback so it lands in the incident trace.

Failure handling, measured necessary: on 14 Dec 2026 every Gemini model on our key returned
503 "high demand" or 429 on some calls. Each call goes through up to three layers:
(1) the SDK retries timeouts and 5xx with exponential back-off (429 is handled by the quota
    circuit breaker below instead);
(2) an answer that does not match the schema gets ONE repair turn on the same model: the model
    sees its answer and the validation errors and returns corrected JSON (the pattern of the
    Instructor library and LangChain's output-fixing parser);
(3) the fallback model, if the primary still fails; then `LLMError`, and the workflow uses
    rule-based output flagged for manual review (KB-05 section 7.1).

The provider is one class with three methods; an OpenAI-compatible endpoint (e.g.
OpenVINO Model Server for a fully local deployment) would be a second class with the
same methods.
"""

import json
import logging
import math
import re
import threading
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, TypeVar

from google import genai
from google.genai import types
from pydantic import BaseModel, ValidationError

from cognicity.config import get_settings

log = logging.getLogger("centre.llm")
T = TypeVar("T", bound=BaseModel)


class LLMError(RuntimeError):
    """Gemini failed after one retry (network, quota, or output that does not match the schema)."""


@dataclass
class LLMCall:
    purpose: str
    model: str
    latency_ms: int
    input_tokens: int = 0
    output_tokens: int = 0
    thinking_tokens: int = 0
    ok: bool = True
    error: str = ""
    tool_calls: list[dict] = field(default_factory=list)
    output: Any = None

    def as_dict(self) -> dict:
        return asdict(self)


Recorder = Callable[[LLMCall], None]


def _noop(_call: LLMCall) -> None:
    pass


def _usage(resp) -> tuple[int, int, int]:
    u = getattr(resp, "usage_metadata", None)
    if u is None:
        return 0, 0, 0
    return u.prompt_token_count or 0, u.candidates_token_count or 0, u.thoughts_token_count or 0


def _image_part(path: Path) -> types.Part:
    mime = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
    return types.Part.from_bytes(data=path.read_bytes(), mime_type=mime)


class Gemini:
    def __init__(
        self,
        api_key: str,
        model: str,
        fallback_model: str,
        embed_model: str,
        embed_dim: int,
        thinking: str,
        timeout_s: float,
    ):
        if not api_key:
            raise LLMError("GEMINI_API_KEY is not set")
        # 429 is left out of the blind retries: a daily quota does not recover in seconds, and a
        # per-minute one says how long to wait. Both are handled by the cool-down below.
        retry = types.HttpRetryOptions(
            attempts=4,
            initial_delay=1.0,
            max_delay=8.0,
            exp_base=2.0,
            http_status_codes=[408, 500, 502, 503, 504],
        )
        self.client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=int(timeout_s * 1000), retry_options=retry),
        )
        self.model, self.embed_model, self.embed_dim = model, embed_model, embed_dim
        self.models = [m for m in (model, fallback_model) if m]
        self.thinking = types.ThinkingConfig(thinking_level=thinking) if thinking else None
        self._cool: dict[str, float] = {}  # model -> monotonic time it may be tried again
        self._lock = threading.Lock()

    def _ready(self) -> list[str]:
        """Models not in a quota cool-down, primary first. Never empty: if all are cooling, the
        last one is tried anyway so the caller gets a fast, real error."""
        now = time.monotonic()
        return [m for m in self.models if self._cool.get(m, 0.0) <= now] or self.models[-1:]

    def _cool_down(self, model: str, e: Exception) -> None:
        """Circuit breaker for quota errors: skip a model whose quota is spent instead of paying
        retries and back-off on every call. Daily quotas are re-checked hourly."""
        text = str(e)
        if "429" not in text and "RESOURCE_EXHAUSTED" not in text:
            return
        daily = "PerDay" in text
        secs = 3600.0 if daily else (_quota_wait(e) or 30.0)
        with self._lock:
            self._cool[model] = time.monotonic() + secs
        log.warning(
            "%s: %s quota spent; using the next model for %.0f s", model, "daily" if daily else "rate", secs
        )

    # --- structured output -------------------------------------------------------------

    def structured(
        self,
        *,
        purpose: str,
        system: str,
        prompt: str,
        schema: type[T],
        images: list[Path] | None = None,
        history: list[types.Content] | None = None,
        record: Recorder = _noop,
        temperature: float = 0.2,
    ) -> T:
        """One call whose answer must validate against `schema`. Retried once on failure."""
        parts = [types.Part(text=prompt)] + [_image_part(p) for p in images or []]
        contents = [*(history or []), types.Content(role="user", parts=parts)]
        config = types.GenerateContentConfig(
            system_instruction=system,
            response_mime_type="application/json",
            response_json_schema=schema.model_json_schema(),
            temperature=temperature,
            thinking_config=self.thinking,
        )
        last = ""
        for model in self._ready():
            t0 = time.perf_counter()
            try:
                resp = self.client.models.generate_content(model=model, contents=contents, config=config)
            except Exception as e:  # noqa: BLE001 - network boundary: any failure moves on to the fallback
                self._cool_down(model, e)
                last = f"{type(e).__name__}: {str(e)[:300]}"
                record(LLMCall(purpose, model, _ms(t0), ok=False, error=last))
                log.warning("%s on %s failed: %s", purpose, model, last)
                continue
            i, o, th = _usage(resp)
            try:
                obj = schema.model_validate_json(resp.text or "")
            except ValidationError as e:
                record(LLMCall(purpose, model, _ms(t0), i, o, th, ok=False, error=f"schema: {_problems(e)}"))
                obj = self._repair(purpose, model, contents, config, resp.text or "", e, schema, record)
                if obj is None:
                    last = f"schema: {_problems(e)}"
                    continue
                return obj
            record(LLMCall(purpose, model, _ms(t0), i, o, th, output=json.loads(obj.model_dump_json())))
            return obj
        raise LLMError(f"{purpose}: {last}")

    def _repair(self, purpose, model, contents, config, answer, error, schema, record):
        """One repair turn on the same model: cheaper than a model switch, and the model keeps its
        context. Returns None if the repaired answer still fails, so the caller moves on."""
        fix = [
            *contents,
            types.Content(role="model", parts=[types.Part(text=answer)]),
            types.Content(
                role="user",
                parts=[
                    types.Part(
                        text=f"Your JSON does not match the required schema: {_problems(error)}. "
                        "Return the corrected JSON only."
                    )
                ],
            ),
        ]
        t0 = time.perf_counter()
        try:
            resp = self.client.models.generate_content(model=model, contents=fix, config=config)
            obj = schema.model_validate_json(resp.text or "")
        except Exception as e:  # noqa: BLE001 - a failed repair falls through to the next model
            self._cool_down(model, e)
            record(
                LLMCall(
                    f"{purpose}:repair", model, _ms(t0), ok=False, error=f"{type(e).__name__}: {str(e)[:300]}"
                )
            )
            return None
        i, o, th = _usage(resp)
        record(
            LLMCall(f"{purpose}:repair", model, _ms(t0), i, o, th, output=json.loads(obj.model_dump_json()))
        )
        log.info("%s on %s: repaired after a schema error", purpose, model)
        return obj

    # --- tool loop ---------------------------------------------------------------------

    def tool_loop(
        self,
        *,
        purpose: str,
        system: str,
        prompt: str,
        tools: dict[str, Callable[..., Any]],
        declarations: list[types.FunctionDeclaration],
        schema: type[T],
        max_steps: int = 4,
        record: Recorder = _noop,
    ) -> tuple[T, list[dict]]:
        """Let the model call tools (at most `max_steps` calls), then answer in `schema`.

        Same idea as an ADK LlmAgent with tools and an output_schema. Tool calls are executed
        here, by our code, with the arguments validated by the function itself.
        """
        config = types.GenerateContentConfig(
            system_instruction=system,
            tools=[types.Tool(function_declarations=declarations)],
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            temperature=0.2,
            thinking_config=self.thinking,
        )
        contents = [types.Content(role="user", parts=[types.Part(text=prompt)])]
        tool_log: list[dict] = []
        steps = 0
        while steps < max_steps:
            t0 = time.perf_counter()
            try:
                model, resp = self._generate(contents, config)
            except LLMError as e:
                record(LLMCall(purpose, self.model, _ms(t0), ok=False, error=str(e)))
                raise
            calls = resp.function_calls or []
            i, o, th = _usage(resp)
            used = [{"name": c.name, "args": c.args} for c in calls]
            record(LLMCall(purpose, model, _ms(t0), i, o, th, tool_calls=used))
            if not calls:
                break
            contents.append(resp.candidates[0].content)  # keeps the model's thought signatures
            replies = []
            for c in calls[: max_steps - steps]:
                steps += 1
                fn = tools.get(c.name)
                try:
                    result = fn(**(c.args or {})) if fn else {"error": f"unknown tool {c.name}"}
                except Exception as e:  # noqa: BLE001 - a tool failure is information for the model
                    result = {"error": f"{type(e).__name__}: {e}"}
                tool_log.append({"tool": c.name, "args": dict(c.args or {}), "result": result})
                replies.append(types.Part.from_function_response(name=c.name, response={"result": result}))
            contents.append(types.Content(role="user", parts=replies))
        final = self.structured(
            purpose=f"{purpose}:answer",
            system=system,
            prompt="Using the evidence and tool results above, give your answer in the required JSON format.",
            schema=schema,
            history=contents,
            record=record,
        )
        return final, tool_log

    def _generate(self, contents, config):
        """Primary model, then the fallback. Note: a conversation that already holds the primary
        model's thought signatures is continued on the fallback without them; acceptable here."""
        last = ""
        for model in self._ready():
            try:
                return model, self.client.models.generate_content(
                    model=model, contents=contents, config=config
                )
            except Exception as e:  # noqa: BLE001 - network boundary, as in structured()
                self._cool_down(model, e)
                last = f"{type(e).__name__}: {str(e)[:300]}"
                log.warning("tool step on %s failed: %s", model, last)
        raise LLMError(last)

    # --- embeddings --------------------------------------------------------------------

    def embed(self, texts: list[str], task: str) -> list[list[float]]:
        """`task` is RETRIEVAL_DOCUMENT for the knowledge base, RETRIEVAL_QUERY for questions.
        Vectors are L2-normalised (needed when the dimension is reduced below the native size)."""
        out: list[list[float]] = []
        for i in range(0, len(texts), 50):
            batch = texts[i : i + 50]
            config = types.EmbedContentConfig(task_type=task, output_dimensionality=self.embed_dim)
            # one Content per text: a plain list of strings is read as ONE multi-part input by
            # multimodal embedding models and returns a single vector
            contents = [types.Content(parts=[types.Part(text=t)]) for t in batch]
            for attempt in range(4):
                try:  # the SDK retries 429/5xx with short back-off; a per-minute quota needs longer
                    resp = self.client.models.embed_content(
                        model=self.embed_model, contents=contents, config=config
                    )
                    break
                except Exception as e:
                    wait = _quota_wait(e)
                    if wait is None or attempt == 3:
                        raise LLMError(f"embed: {type(e).__name__}: {str(e)[:300]}") from e
                    log.warning("embedding quota reached; waiting %.0f s as the API asks", wait)
                    time.sleep(wait)
            if len(resp.embeddings) != len(batch):
                raise LLMError(f"embed: asked for {len(batch)} vectors, got {len(resp.embeddings)}")
            for e in resp.embeddings:
                n = math.sqrt(sum(v * v for v in e.values)) or 1.0
                out.append([v / n for v in e.values])
        return out


def _problems(e: ValidationError) -> str:
    """Pydantic errors as one short line the model can act on: 'actions.2.kind: Input should be ...'."""
    parts = [f"{'.'.join(map(str, x['loc'])) or 'answer'}: {x['msg']}" for x in e.errors()[:8]]
    return "; ".join(parts)[:900]


def _quota_wait(e: Exception) -> float | None:
    """Seconds to wait if `e` is a 429 that names a retry delay (per-minute quotas), else None."""
    text = str(e)
    if "429" not in text and "RESOURCE_EXHAUSTED" not in text:
        return None
    m = re.search(r"retry in ([\d.]+)s", text) or re.search(r"'retryDelay': '(\d+)s'", text)
    return min(float(m.group(1)) + 1.0, 65.0) if m else 30.0


def quiet_http_logs() -> None:
    """The SDK logs every HTTP request at INFO; keep our logs readable."""
    for name in ("httpx", "httpx2", "google_genai", "google_genai._api_client"):
        logging.getLogger(name).setLevel(logging.WARNING)


def _ms(t0: float) -> int:
    return int((time.perf_counter() - t0) * 1000)


@lru_cache
def get_llm() -> Gemini:
    s = get_settings()
    return Gemini(
        s.gemini_api_key,
        s.llm_model,
        s.llm_fallback_model,
        s.embed_model,
        s.embed_dim,
        s.llm_thinking,
        s.llm_timeout_s,
    )
