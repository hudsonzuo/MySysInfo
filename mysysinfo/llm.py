import time
from typing import Type, TypeVar

import ollama
from pydantic import BaseModel

from . import config

T = TypeVar("T", bound=BaseModel)


class LLMError(Exception):
    pass


LLM_STATS: list[dict] = []
PHASE = "-"


def reset_llm_stats() -> None:
    LLM_STATS.clear()


def set_phase(phase: str) -> None:
    """当前管线阶段盖章（U/P/C）——供 timing 报告按阶段归因 LLM 调用。"""
    global PHASE
    PHASE = phase


def _collect_stats(resp, model: str, wall_ms: float = 0.0) -> None:
    """采集 ollama 单次调用计量（prompt/eval token 数与耗时）——供 timing 调查。"""

    def g(name):
        v = getattr(resp, name, None)
        if v is None and isinstance(resp, dict):
            v = resp.get(name)
        return v

    LLM_STATS.append({
        "phase": PHASE,
        "model": model,
        "prompt_toks": g("prompt_eval_count"),
        "eval_toks": g("eval_count"),
        "prompt_ms": (g("prompt_eval_duration") or 0) / 1e6,
        "eval_ms": (g("eval_duration") or 0) / 1e6,
        "load_ms": (g("load_duration") or 0) / 1e6,
        "wall_ms": wall_ms,
    })


def make_client(timeout_s: float | None = None) -> ollama.Client:
    return ollama.Client(host=config.OLLAMA_HOST, timeout=timeout_s or config.LLM_TIMEOUT_S)


def check_ollama(client: ollama.Client | None = None) -> bool:
    client = client or make_client()
    try:
        client.list()
        return True
    except Exception:
        return False


def chat_structured(
    schema: Type[T],
    system: str,
    user: str,
    *,
    client: ollama.Client | None = None,
    model: str | None = None,
    retries: int | None = None,
    temperature: float | None = None,
    format_schema: dict | None = None,
    think: bool | None = None,
    num_predict: int | None = None,
    num_ctx: int | None = None,
) -> T:
    client = client or make_client()
    model = model or config.MODEL
    attempts = (config.LLM_RETRIES if retries is None else retries) + 1
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]
    last_exc: Exception | None = None
    for _ in range(attempts):
        try:
            kwargs = dict(
                model=model,
                messages=messages,
                format=format_schema or schema.model_json_schema(),
                options={"temperature": config.LLM_TEMPERATURE if temperature is None else temperature,
                         "num_predict": config.LLM_MAX_TOKENS if num_predict is None else num_predict,
                         "num_ctx": config.LLM_NUM_CTX if num_ctx is None else num_ctx},
            )
            if think is not None:
                kwargs["think"] = think
            _t_call = time.monotonic()
            resp = client.chat(**kwargs)
            _wall_ms = (time.monotonic() - _t_call) * 1000
            _collect_stats(resp, model, _wall_ms)
            content = resp.message.content
            if not content:
                raise ValueError("empty content")
            return schema.model_validate_json(content)
        except Exception as exc:
            last_exc = exc
    raise LLMError(str(last_exc))
