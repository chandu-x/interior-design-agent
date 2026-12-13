"""LLM client wrapper with a mock mode.

Real mode: calls Mistral chat completions with tool-calling.
Mock mode: a scripted planner that mimics the agent loop deterministically,
so the full system (tools + loop + evals) runs with no API key.

Rate-limit strategy:
- Space calls out by MIN_API_INTERVAL_S between requests.
- On 429, retry up to _MAX_RETRIES times with exponential backoff (capped at 20s).
- If all retries are exhausted, automatically fall back to mock mode so the
  user always gets a valid answer instead of a 500 error.
"""
import logging
import time

from .config import USE_MOCK, MISTRAL_API_KEY, AGENT_MODEL, MIN_API_INTERVAL_S

logger = logging.getLogger(__name__)


class LLMError(RuntimeError):
    pass


# Rate-limit handling
_MIN_INTERVAL_S = MIN_API_INTERVAL_S
_MAX_RETRIES = 4
_last_call_ts = [0.0]


def _throttle():
    """Enforce minimum gap between API calls to stay under free-tier RPS limit."""
    gap = time.monotonic() - _last_call_ts[0]
    if gap < _MIN_INTERVAL_S:
        wait = _MIN_INTERVAL_S - gap
        logger.debug("Throttling: sleeping %.2fs before next API call", wait)
        time.sleep(wait)
    _last_call_ts[0] = time.monotonic()


def _is_rate_limit(err) -> bool:
    s = str(err).lower()
    return "429" in s or "rate limit" in s or "too many requests" in s


def _with_backoff(fn):
    """Retry fn() on rate-limit errors with exponential backoff.
    
    Returns (result, rate_limited) where rate_limited=True means
    all retries were exhausted and caller should fall back to mock.
    """
    delay = 2.0
    last_err = None
    for attempt in range(_MAX_RETRIES):
        _throttle()
        try:
            return fn(), False
        except Exception as e:
            if not _is_rate_limit(e):
                raise  # non-rate-limit errors bubble up immediately
            last_err = e
            wait = min(delay, 20.0)  # cap sleep so gunicorn worker stays alive
            logger.warning(
                "Mistral rate limit hit (attempt %d/%d), waiting %.1fs ...",
                attempt + 1, _MAX_RETRIES, wait
            )
            time.sleep(wait)
            delay *= 2

    # All retries exhausted — signal caller to fall back to mock
    logger.error("Mistral rate limit: all %d retries exhausted. Falling back to mock mode.", _MAX_RETRIES)
    return None, True


def _use_mock(force_mock=None):
    """Decide the effective mode. A per-request override wins over the .env
    default, but real mode always requires a key (falls back to mock)."""
    if force_mock is True:
        return True
    if force_mock is False:
        return not MISTRAL_API_KEY  # asked for real but no key -> mock fallback
    return USE_MOCK or not MISTRAL_API_KEY


def chat(messages, tools=None, model=None, temperature=0.2, force_mock=None):
    """Return a Mistral-style response message dict with optional tool_calls.
    
    If the real API hits rate limits after all retries, automatically falls
    back to mock mode so the user always gets a response.
    """
    if _use_mock(force_mock):
        from .mock_llm import mock_chat
        return mock_chat(messages, tools)
    
    result, rate_limited = _real_chat(messages, tools, model or AGENT_MODEL, temperature)
    
    if rate_limited:
        # Graceful fallback: run mock instead of returning 500
        logger.info("Falling back to mock_chat due to rate limiting.")
        from .mock_llm import mock_chat
        msg = mock_chat(messages, tools)
        # Inject a note so the user knows what happened
        if msg.get("content") and not msg.get("tool_calls"):
            msg["content"] = (
                "⚠️ *AI mode temporarily unavailable due to API rate limits — "
                "showing rule-based response instead.*\n\n" + msg["content"]
            )
        return msg
    
    return result


def _to_sdk_messages(messages):
    """Convert internal message dicts to Mistral SDK format."""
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
    """Call Mistral API. Returns (response_dict, rate_limited_bool)."""
    try:
        from mistralai.client import Mistral
    except ImportError as e:
        raise LLMError("mistralai not installed; pip install mistralai") from e

    client = Mistral(api_key=MISTRAL_API_KEY)

    resp, rate_limited = _with_backoff(lambda: client.chat.complete(
        model=model,
        messages=_to_sdk_messages(messages),
        tools=tools,
        tool_choice="auto",
        temperature=temperature,
    ))

    if rate_limited:
        return None, True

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
    return out, False


def judge(prompt, model=None, force_mock=None):
    """Single-shot completion for the LLM-as-judge scorer."""
    if _use_mock(force_mock):
        from .mock_llm import mock_judge
        return mock_judge(prompt)
    from .config import JUDGE_MODEL
    from mistralai.client import Mistral
    client = Mistral(api_key=MISTRAL_API_KEY)
    resp, rate_limited = _with_backoff(lambda: client.chat.complete(
        model=model or JUDGE_MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.0,
    ))
    if rate_limited:
        from .mock_llm import mock_judge
        return mock_judge(prompt)
    return resp.choices[0].message.content
