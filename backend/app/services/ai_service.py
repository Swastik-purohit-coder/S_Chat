"""Async Ollama client for Qwen3 4B inference and NDJSON streaming."""

from collections.abc import AsyncGenerator
import json
import logging
import re
from urllib.parse import urlsplit

import httpx

from app.core.config import (
    IS_PRODUCTION,
    IS_SERVERLESS,
    OLLAMA_API_KEY,
    OLLAMA_BASE_URL,
    OLLAMA_CONNECT_TIMEOUT_SECONDS,
    OLLAMA_GREETING_NUM_PREDICT,
    OLLAMA_KEEP_ALIVE,
    OLLAMA_MODEL,
    OLLAMA_NUM_CTX,
    OLLAMA_NUM_PREDICT,
    OLLAMA_TEMPERATURE,
    OLLAMA_THINK,
    OLLAMA_THINK_PARAM_MODE,
    OLLAMA_TIMEOUT_SECONDS,
    OLLAMA_TOP_P,
)

logger = logging.getLogger(__name__)

_GREETING_PATTERN = re.compile(
    r"^(hi|hello|hey|yo|sup|good\s+(morning|afternoon|evening)|greetings|thanks|thank\s+you)[!.,\s]*$",
    re.IGNORECASE,
)
_THINK_TAG_PATTERN = re.compile(r"<think>.*?(?:</think>|$)\s*", re.DOTALL | re.IGNORECASE)
_OPEN_THINK_TAG = "<think>"
_CLOSE_THINK_TAG = "</think>"

_async_client: httpx.AsyncClient | None = None
_model_supports_think_false_cache: dict[str, bool] = {}


class AIProviderError(RuntimeError):
    """Structured error raised when Ollama inference fails."""

    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.status_code = status_code


def _is_local_ollama_url(url: str) -> bool:
    host = (urlsplit(url).hostname or "").lower()
    return host in {"localhost", "127.0.0.1", "::1"}


def _ensure_ollama_configured() -> None:
    if not OLLAMA_BASE_URL:
        raise AIProviderError(
            "AI service is not configured. Set OLLAMA_BASE_URL.",
            status_code=503,
        )

    parsed = urlsplit(OLLAMA_BASE_URL)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise AIProviderError(
            "Invalid OLLAMA_BASE_URL.",
            status_code=503,
        )

    is_local = _is_local_ollama_url(OLLAMA_BASE_URL)
    if IS_SERVERLESS and is_local:
        raise AIProviderError(
            "Localhost Ollama URLs are not reachable in serverless production.",
            status_code=503,
        )

    if IS_PRODUCTION and not is_local and not OLLAMA_API_KEY:
        raise AIProviderError(
            "OLLAMA_API_KEY is not configured for remote Ollama access.",
            status_code=503,
        )


def init_ai_client() -> httpx.AsyncClient:
    """Create or reuse the pooled AsyncClient for Ollama requests."""
    global _async_client

    if _async_client is None or _async_client.is_closed:
        base_url = OLLAMA_BASE_URL or "http://127.0.0.1:11434"
        headers: dict[str, str] = {}
        if OLLAMA_API_KEY and not _is_local_ollama_url(base_url):
            headers["Authorization"] = f"Bearer {OLLAMA_API_KEY}"

        _async_client = httpx.AsyncClient(
            base_url=base_url,
            headers=headers,
            timeout=httpx.Timeout(
                connect=OLLAMA_CONNECT_TIMEOUT_SECONDS,
                read=OLLAMA_TIMEOUT_SECONDS,
                write=30.0,
                pool=10.0,
            ),
            limits=httpx.Limits(
                max_connections=20,
                max_keepalive_connections=10,
            ),
        )

    return _async_client


async def close_ai_client() -> None:
    """Close the shared Ollama HTTP client gracefully on shutdown."""
    global _async_client

    if _async_client is not None and not _async_client.is_closed:
        await _async_client.aclose()

    _async_client = None


def _get_client() -> httpx.AsyncClient:
    return init_ai_client()


def is_simple_greeting(messages: list[dict[str, str]]) -> bool:
    """Return True when the latest user turn is a short conversational greeting."""
    for msg in reversed(messages):
        if msg.get("role") == "user":
            return bool(_GREETING_PATTERN.match((msg.get("content") or "").strip()))
    return False


def _template_supports_think_disable(show_data: dict[str, object]) -> bool:
    """Return True only when the model template cleanly supports disabling <think>."""
    model_info = show_data.get("model_info")
    if isinstance(model_info, dict):
        finetune = str(model_info.get("general.finetune") or "").strip().lower()
        if finetune == "thinking":
            # Thinking-only fine-tunes (e.g. Qwen3-4B-Thinking-2507) still emit
            # chain-of-thought; keeping Ollama's think parser enabled isolates it
            # in message.thinking instead of leaking it into message.content.
            return False

    template = str(show_data.get("template") or "")
    if "<think>" in template.lower():
        # Check whether the trailing <think> turn injection is guarded by a think flag.
        tail = template[-250:].lower()
        if "<think>" in tail and ".thinking" not in tail and "isthinkset" not in tail:
            return False
    return True


async def _should_send_think_false() -> bool:
    """Determine whether to send think=false to Ollama without breaking parser separation."""
    if OLLAMA_THINK:
        return False
    if OLLAMA_THINK_PARAM_MODE == "always_false":
        return True
    if OLLAMA_THINK_PARAM_MODE in {"omit", "never"}:
        return False

    cached = _model_supports_think_false_cache.get(OLLAMA_MODEL)
    if cached is not None:
        return cached

    client = _get_client()
    try:
        res = await client.post("/api/show", json={"model": OLLAMA_MODEL}, timeout=10.0)
        if res.status_code == 200:
            data = res.json()
            if isinstance(data, dict):
                supported = _template_supports_think_disable(data)
                _model_supports_think_false_cache[OLLAMA_MODEL] = supported
                logger.info(
                    "Detected Ollama model '%s' think=false support: %s",
                    OLLAMA_MODEL,
                    supported,
                )
                return supported
    except Exception as exc:
        logger.debug("Could not inspect /api/show for %s: %s", OLLAMA_MODEL, exc)

    # Safe default when /api/show is unavailable: omit think=false so Ollama keeps
    # any <think> block isolated in message.thinking rather than message.content.
    return False


def _prepare_payload(
    messages: list[dict[str, str]],
    *,
    stream: bool,
    think_flag: bool | None = None,
) -> dict[str, object]:
    simple_greeting = is_simple_greeting(messages)
    prepared_messages = [dict(m) for m in messages]

    if (
        simple_greeting
        and prepared_messages
        and prepared_messages[0].get("role") == "system"
    ):
        prepared_messages[0]["content"] = (
            f"{prepared_messages[0]['content']} "
            "For simple greetings, reply in 1 concise, friendly sentence."
        )

    payload: dict[str, object] = {
        "model": OLLAMA_MODEL,
        "messages": prepared_messages,
        "stream": stream,
        "keep_alive": OLLAMA_KEEP_ALIVE,
        "options": {
            "num_ctx": OLLAMA_NUM_CTX,
            "num_predict": (
                min(OLLAMA_NUM_PREDICT, OLLAMA_GREETING_NUM_PREDICT)
                if simple_greeting
                else OLLAMA_NUM_PREDICT
            ),
            "temperature": OLLAMA_TEMPERATURE,
            "top_p": OLLAMA_TOP_P,
        },
    }
    if think_flag is not None:
        payload["think"] = think_flag
    return payload


def _clean_content(text: str) -> str:
    """Strip any <think>...</think> blocks or orphan </think> prefixes."""
    lowered = text.lower()
    if "<think>" in lowered:
        text = _THINK_TAG_PATTERN.sub("", text)
        lowered = text.lower()
    if "</think>" in lowered:
        close_idx = lowered.rfind("</think>")
        text = text[close_idx + len("</think>"):]
    return text.strip()


def _trailing_prefix_len(text: str, tag: str) -> int:
    lowered = text.lower()
    max_check = min(len(lowered), len(tag) - 1)
    for size in range(max_check, 0, -1):
        if lowered.endswith(tag[:size]):
            return size
    return 0


class _ThinkTagStreamFilter:
    """Incrementally strips <think>...</think> sections across streamed content chunks."""

    def __init__(self) -> None:
        self._in_think = False
        self._buf = ""

    def feed(self, chunk: str) -> tuple[str, str]:
        self._buf += chunk
        visible_parts: list[str] = []
        thinking_parts: list[str] = []

        while self._buf:
            if self._in_think:
                end_idx = self._buf.lower().find(_CLOSE_THINK_TAG)
                if end_idx != -1:
                    if end_idx > 0:
                        thinking_parts.append(self._buf[:end_idx])
                    self._buf = self._buf[end_idx + len(_CLOSE_THINK_TAG):]
                    self._in_think = False
                    continue
                keep = _trailing_prefix_len(self._buf, _CLOSE_THINK_TAG)
                emit_len = len(self._buf) - keep
                if emit_len > 0:
                    thinking_parts.append(self._buf[:emit_len])
                    self._buf = self._buf[emit_len:]
                break

            start_idx = self._buf.lower().find(_OPEN_THINK_TAG)
            if start_idx != -1:
                if start_idx > 0:
                    visible_parts.append(self._buf[:start_idx])
                self._buf = self._buf[start_idx + len(_OPEN_THINK_TAG):]
                self._in_think = True
                continue
            keep = _trailing_prefix_len(self._buf, _OPEN_THINK_TAG)
            emit_len = len(self._buf) - keep
            if emit_len > 0:
                visible_parts.append(self._buf[:emit_len])
                self._buf = self._buf[emit_len:]
            break

        return "".join(visible_parts), "".join(thinking_parts)

    def finalize(self) -> tuple[str, str]:
        remaining = self._buf
        self._buf = ""
        if self._in_think:
            return "", remaining
        return remaining, ""


async def warm_up_model() -> None:
    """Preload the Ollama model into memory on startup without generating tokens."""
    if not OLLAMA_BASE_URL:
        logger.info("Ollama warm-up skipped: URL not configured.")
        return

    client = _get_client()
    try:
        response = await client.post(
            "/api/chat",
            json={
                "model": OLLAMA_MODEL,
                "messages": [],
                "think": False,
                "keep_alive": OLLAMA_KEEP_ALIVE,
                "options": {"num_ctx": OLLAMA_NUM_CTX},
            },
            timeout=60.0,
        )
        response.raise_for_status()
        logger.info("Ollama model '%s' warmed up (keep_alive=%s).", OLLAMA_MODEL, OLLAMA_KEEP_ALIVE)
    except Exception as exc:
        logger.warning("Ollama warm-up skipped: %s", exc)


async def generate_ai_response(messages: list[dict[str, str]]) -> str:
    """Send a non-streaming chat completion request to Ollama."""
    _ensure_ollama_configured()

    client = _get_client()
    send_think_false = await _should_send_think_false()
    think_flag: bool | None = False if send_think_false else None
    payload = _prepare_payload(messages, stream=False, think_flag=think_flag)

    try:
        response = await client.post("/api/chat", json=payload)
        if response.status_code == 400 and think_flag is not None:
            # Fallback for older Ollama servers that reject the top-level "think" field.
            payload = _prepare_payload(messages, stream=False, think_flag=None)
            response = await client.post("/api/chat", json=payload)

        response.raise_for_status()
        data = response.json()

        if isinstance(data, dict) and data.get("error"):
            raise AIProviderError(str(data["error"]), status_code=502)

        msg = data.get("message") if isinstance(data, dict) else {}
        if not isinstance(msg, dict):
            msg = {}

        raw_reply = msg.get("content", "")
        reply = _clean_content(raw_reply) if isinstance(raw_reply, str) else ""

        if not reply.strip():
            has_hidden_thinking = bool(msg.get("thinking")) or (
                isinstance(raw_reply, str) and "<think>" in raw_reply.lower()
            )
            done_reason = str(data.get("done_reason") or "").strip().lower()
            if has_hidden_thinking or done_reason == "length":
                raise AIProviderError(
                    "The AI model hit its limit while reasoning without returning a visible answer. Please retry or simplify your prompt.",
                    status_code=502,
                )
            raise AIProviderError(
                "The AI model returned an empty response. Please try again.",
                status_code=502,
            )

        return reply

    except AIProviderError:
        raise
    except httpx.TimeoutException as error:
        raise AIProviderError(
            "AI response timed out while waiting for the model.",
            status_code=504,
        ) from error
    except httpx.HTTPStatusError as error:
        raise AIProviderError(
            f"Ollama error: HTTP {error.response.status_code}",
            status_code=502,
        ) from error
    except httpx.RequestError as error:
        raise AIProviderError(
            "Unable to connect to the Ollama service.",
            status_code=503,
        ) from error
    except ValueError as error:
        raise AIProviderError(
            "Invalid JSON response from Ollama.",
            status_code=502,
        ) from error


async def stream_ai_response(
    messages: list[dict[str, str]],
) -> AsyncGenerator[dict[str, object], None]:
    """Stream Ollama /api/chat NDJSON chunks into clean content/done events."""
    _ensure_ollama_configured()

    client = _get_client()
    send_think_false = await _should_send_think_false()
    think_attempts: tuple[bool | None, ...] = (False, None) if send_think_false else (None,)
    has_content = False
    has_thinking = False
    saw_done = False
    think_filter = _ThinkTagStreamFilter()

    try:
        for idx, think_flag in enumerate(think_attempts):
            payload = _prepare_payload(
                messages,
                stream=True,
                think_flag=think_flag,
            )
            async with client.stream("POST", "/api/chat", json=payload) as response:
                if response.status_code == 400 and idx + 1 < len(think_attempts):
                    # Retry cleanly without top-level "think" if upstream rejects it.
                    continue

                response.raise_for_status()

                async for raw_line in response.aiter_lines():
                    line = raw_line.strip()
                    if not line:
                        continue

                    try:
                        chunk = json.loads(line)
                    except ValueError:
                        logger.warning("Skipping malformed NDJSON line from Ollama.")
                        continue

                    if not isinstance(chunk, dict):
                        continue

                    if chunk.get("error"):
                        raise AIProviderError(str(chunk["error"]), status_code=502)

                    msg = chunk.get("message")
                    if not isinstance(msg, dict):
                        msg = {}

                    thinking_delta = msg.get("thinking")
                    if isinstance(thinking_delta, str) and thinking_delta:
                        has_thinking = True
                        if OLLAMA_THINK:
                            yield {"type": "thinking", "delta": thinking_delta}

                    content_delta = msg.get("content")
                    if isinstance(content_delta, str) and content_delta:
                        visible_delta, inline_thinking = think_filter.feed(content_delta)
                        if inline_thinking:
                            has_thinking = True
                            if OLLAMA_THINK:
                                yield {"type": "thinking", "delta": inline_thinking}

                        if visible_delta:
                            if not has_content:
                                visible_delta = visible_delta.lstrip("\r\n")
                            if visible_delta:
                                has_content = True
                                yield {"type": "delta", "delta": visible_delta}

                    if chunk.get("done"):
                        saw_done = True
                        trailing_visible, trailing_thinking = think_filter.finalize()
                        if trailing_thinking:
                            has_thinking = True
                            if OLLAMA_THINK:
                                yield {"type": "thinking", "delta": trailing_thinking}
                        if trailing_visible:
                            if not has_content:
                                trailing_visible = trailing_visible.lstrip("\r\n")
                            if trailing_visible:
                                has_content = True
                                yield {"type": "delta", "delta": trailing_visible}

                        done_reason = str(chunk.get("done_reason") or "").strip().lower()
                        if not has_content:
                            if has_thinking or done_reason == "length":
                                raise AIProviderError(
                                    "The AI model finished or hit its token limit before generating a visible answer. Please retry or ask a simpler prompt.",
                                    status_code=502,
                                )
                            raise AIProviderError(
                                "The AI model finished without generating any response text. Please try again.",
                                status_code=502,
                            )

                        yield {
                            "type": "done",
                            "prompt_tokens": int(chunk.get("prompt_eval_count") or 0),
                            "completion_tokens": int(chunk.get("eval_count") or 0),
                            "done_reason": done_reason or None,
                        }
                        return

                # Exited client.stream cleanly without breaking into another retry
                break

        if not saw_done:
            raise AIProviderError(
                "AI stream ended before completion (upstream connection interrupted)."
                if has_content
                else "AI stream timed out or disconnected before producing a response.",
                status_code=502 if has_content else 504,
            )

    except AIProviderError:
        raise
    except httpx.TimeoutException as error:
        raise AIProviderError(
            "AI response timed out while waiting for tokens.",
            status_code=504,
        ) from error
    except httpx.HTTPStatusError as error:
        raise AIProviderError(
            f"Ollama error: HTTP {error.response.status_code}",
            status_code=502,
        ) from error
    except httpx.RequestError as error:
        raise AIProviderError(
            "Unable to connect to the Ollama service.",
            status_code=503,
        ) from error
    except ValueError as error:
        raise AIProviderError(
            "Invalid streaming response from Ollama.",
            status_code=502,
        ) from error
