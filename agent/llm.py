"""LLM client wrapper with a mock mode.

Real mode: calls Mistral chat completions with tool-calling.
Mock mode: a scripted planner that mimics the agent loop deterministically,
so the full system (tools + loop + evals) runs with no API key.
"""
import time

from .config import USE_MOCK, MISTRAL_API_KEY, AGENT_MODEL, MIN_API_INTERVAL_S


class LLMError(RuntimeError):
    pass


# --- Rate-limit handling ---------------------------------------------------
# Mistral's free tier is roughly 1 request/second. The agent makes several
# calls per brief and the eval runs many briefs, so we (a) space calls out and
# (b) retry with exponential backoff on 429 / rate-limit errors.
_MIN_INTERVAL_S = MIN_API_INTERVAL_S   # minimum gap between real API calls
_MAX_RETRIES = 5
_last_call_ts = [0.0]          # mutable holder for the last call timestamp


def _throttle():
    gap = time.monotonic() - _last_call_ts[0]
    if gap < _MIN_INTERVAL_S:
        time.sleep(_MIN_INTERVAL_S - gap)
    _last_call_ts[0] = time.monotonic()


def _is_rate_limit(err) -> bool:
    s = str(err).lower()
    return "429" in s or "rate limit" in s or "too many requests" in s


def _with_backoff(fn):
    """Call fn(), retrying with exponential backoff on rate-limit errors."""
    delay = 1.0
    for attempt in range(_MAX_RETRIES):
        _throttle()
        try:
            return fn()
        except Exception as e:  # noqa: BLE001 - we re-raise non-rate-limit errors
            if not _is_rate_limit(e) or attempt == _MAX_RETRIES - 1:
                raise
            sleep_time = min(delay, 10.0)   # cap at 10s so gunicorn doesn't kill worker
            time.sleep(sleep_time)
            delay *= 2
    raise LLMError("exceeded retries")


def _use_mock(force_mock=None):
    """Decide the effective mode. A per-request override wins over the .env
    default, but real mode always requires a key (falls back to mock)."""
    if force_mock is True:
        return True
    if force_mock is False:
        return not MISTRAL_API_KEY  # asked for real but no key -> mock fallback
    return USE_MOCK or not MISTRAL_API_KEY


def chat(messages, tools=None, model=None, temperature=0.2, force_mock=None):
    """Return a Mistral-style response message dict with optional tool_calls."""
    if _use_mock(force_mock):
        from .mock_llm import mock_chat
        return mock_chat(messages, tools)
    return _real_chat(messages, tools, model or AGENT_MODEL, temperature)


def _to_sdk_messages(messages):
    """Our internal dicts are already Mistral-compatible, but assistant turns
    that carry tool_calls must include the tool_calls in SDK shape. We pass
    role/content/tool_calls/tool_call_id/name through as plain dicts, which the
    Mistral SDK accepts."""
    sdk = []
    for m in messages:
        d = {"role": m["role"], "content": m.get("content", "") or ""}
        if m.get("tool_calls"):
            d["tool_calls"] = [
                {"id": tc["id"], "type": "function",
                 "function": {"name": tc["function"]["name"],
                              "arguments": tc["function"]["arguments"]}}
                for tc in m["tool_calls"]
            ]
        if m["role"] == "tool":
            d["tool_call_id"] = m.get("tool_call_id", m.get("name"))
            d["name"] = m.get("name")
        sdk.append(d)
    return sdk


def _real_chat(messages, tools, model, temperature):
    try:
        from mistralai.client import Mistral
    except ImportError as e:
        raise LLMError("mistralai not installed; pip install mistralai") from e
    client = Mistral(api_key=MISTRAL_API_KEY)
    resp = _with_backoff(lambda: client.chat.complete(
        model=model,
        messages=_to_sdk_messages(messages),
        tools=tools,
        tool_choice="auto",
        temperature=temperature,
    ))
    msg = resp.choices[0].message
    out = {"role": "assistant", "content": msg.content or ""}
    if msg.tool_calls:
        out["tool_calls"] = [
            {
                "id": tc.id,
                "function": {"name": tc.function.name,
                             "arguments": tc.function.arguments},
            }
            for tc in msg.tool_calls
        ]
    return out


def judge(prompt, model=None, force_mock=None):
    """Single-shot completion for the LLM-as-judge scorer."""
    if _use_mock(force_mock):
        from .mock_llm import mock_judge
        return mock_judge(prompt)
    from .config import JUDGE_MODEL
    from mistralai.client import Mistral
    client = Mistral(api_key=MISTRAL_API_KEY)
    resp = _with_backoff(lambda: client.chat.complete(
        model=model or JUDGE_MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.0,
    ))
    return resp.choices[0].message.content
