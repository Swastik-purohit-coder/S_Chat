
from collections.abc import AsyncGenerator
import json
import logging
import os
import re
from urllib.parse import urlsplit

import httpx

from app.core.config import (
    IS_PRODUCTION,
    OLLAMA_BASE_URL,
    OLLAMA_KEEP_ALIVE,
    OLLAMA_MODEL,
    OLLAMA_NUM_CTX,
    OLLAMA_NUM_PREDICT,
    OLLAMA_TEMPERATURE,
    OLLAMA_TIMEOUT_SECONDS,
    OLLAMA_TOP_P,
)

logger = logging.getLogger(__name__)

_GREETING_PATTERN = re.compile(
    r"^(hi|hello|hey|yo|sup|good\s+(morning|afternoon|evening)|greetings|thanks|thank\s+you)[!.,\s]*$",
    re.IGNORECASE,
)
_THINK_TAG_PATTERN = re.compile(r"<think>.*?</think>\s*", re.DOTALL)

OLLAMA_API_KEY = os.getenv("OLLAMA_API_KEY", "").strip()

_async_client: httpx.AsyncClient | None = None


class AIProviderError(RuntimeError):
    """Structured error raised when Ollama inference fails."""

    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.status_code = status_code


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

    if IS_PRODUCTION and parsed.hostname in {"localhost", "127.0.0.1", "::1"}:
        raise AIProviderError(
            "Localhost Ollama URLs are not reachable in production.",
            status_code=503,
        )

    if IS_PRODUCTION and not OLLAMA_API_KEY:
        raise AIProviderError(
            "OLLAMA_API_KEY is not configured.",
            status_code=503,
        )


def init_ai_client() -> httpx.AsyncClient:
    global _async_client

    if _async_client is None or _async_client.is_closed:
        headers = {}

        if OLLAMA_API_KEY:
            headers["Authorization"] = f"Bearer {OLLAMA_API_KEY}"

        _async_client = httpx.AsyncClient(
            base_url=OLLAMA_BASE_URL or "http://127.0.0.1:11434",
            headers=headers,
            timeout=httpx.Timeout(
                connect=15.0,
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
    global _async_client

    if _async_client is not None and not _async_client.is_closed:
        await _async_client.aclose()

    _async_client = None


def _get_client() -> httpx.AsyncClient:
    return init_ai_client()


def is_simple_greeting(messages: list[dict[str, str]]) -> bool:
    for msg in reversed(messages):
        if msg.get("role") == "user":
            return bool(
                _GREETING_PATTERN.match(
                    (msg.get("content") or "").strip()
                )
            )

    return False


def _prepare_payload(
    messages: list[dict[str, str]],
    *,
    stream: bool,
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
            "For simple greetings, keep internal thinking minimal "
            "and reply warmly in 1 concise sentence."
        )

    return {
        "model": OLLAMA_MODEL,
        "messages": prepared_messages,
        "stream": stream,
        "keep_alive": OLLAMA_KEEP_ALIVE,
        "options": {
            "num_ctx": OLLAMA_NUM_CTX,
            "num_predict": (
                min(OLLAMA_NUM_PREDICT, 512)
                if simple_greeting
                else OLLAMA_NUM_PREDICT
            ),
            "temperature": OLLAMA_TEMPERATURE,
            "top_p": OLLAMA_TOP_P,
        },
    }


def _clean_content(text: str) -> str:
    return (
        _THINK_TAG_PATTERN.sub("", text).strip()
        if "<think>" in text
        else text
    )


async def warm_up_model() -> None:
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
                "keep_alive": OLLAMA_KEEP_ALIVE,
                "options": {"num_ctx": OLLAMA_NUM_CTX},
            },
            timeout=60.0,
        )

        response.raise_for_status()

        logger.info(
            "Ollama model '%s' warmed up.",
            OLLAMA_MODEL,
        )

    except Exception as exc:
        logger.warning("Ollama warm-up skipped: %s", exc)


async def generate_ai_response(
    messages: list[dict[str, str]],
) -> str:

    _ensure_ollama_configured()

    client = _get_client()
    payload = _prepare_payload(messages, stream=False)

    try:
        response = await client.post(
            "/api/chat",
            json=payload,
        )

        response.raise_for_status()

        data = response.json()
        raw_reply = data.get("message", {}).get("content", "")

        reply = (
            _clean_content(raw_reply)
            if isinstance(raw_reply, str)
            else ""
        )

        if not reply.strip():
            raise AIProviderError(
                "Empty response from Ollama",
                status_code=502,
            )

        return reply

    except AIProviderError:
        raise

    except httpx.TimeoutException as error:
        raise AIProviderError(
            "AI response timed out.",
            status_code=504,
        ) from error

    except httpx.HTTPStatusError as error:
        raise AIProviderError(
            f"Ollama error: HTTP {error.response.status_code}",
            status_code=502,
        ) from error

    except httpx.RequestError as error:
        raise AIProviderError(
            "Unable to connect to Ollama proxy.",
            status_code=503,
        ) from error

    except ValueError as error:
        raise AIProviderError(
            "Invalid response from Ollama.",
            status_code=502,
        ) from error


async def stream_ai_response(
    messages: list[dict[str, str]],
) -> AsyncGenerator[dict[str, object], None]:

    _ensure_ollama_configured()

    client = _get_client()
    payload = _prepare_payload(messages, stream=True)
    has_content = False

    try:
        async with client.stream(
            "POST",
            "/api/chat",
            json=payload,
        ) as response:

            response.raise_for_status()

            async for line in response.aiter_lines():

                if not line:
                    continue

                try:
                    chunk = json.loads(line)

                except ValueError:
                    continue

                if chunk.get("error"):
                    raise AIProviderError(
                        str(chunk["error"]),
                        status_code=502,
                    )

                msg = chunk.get("message") or {}

                thinking_delta = msg.get("thinking")

                if isinstance(thinking_delta, str) and thinking_delta:
                    yield {
                        "type": "thinking",
                        "delta": thinking_delta,
                    }

                content_delta = msg.get("content")

                if isinstance(content_delta, str) and content_delta:
                    has_content = True

                    yield {
                        "type": "delta",
                        "delta": content_delta,
                    }

                if chunk.get("done"):

                    if not has_content:
                        raise AIProviderError(
                            "Empty response from Ollama",
                            status_code=502,
                        )

                    yield {
                        "type": "done",
                        "prompt_tokens": int(
                            chunk.get("prompt_eval_count") or 0
                        ),
                        "completion_tokens": int(
                            chunk.get("eval_count") or 0
                        ),
                    }

                    return

    except AIProviderError:
        raise

    except httpx.TimeoutException as error:
        raise AIProviderError(
            "AI response timed out.",
            status_code=504,
        ) from error

    except httpx.HTTPStatusError as error:
        raise AIProviderError(
            f"Ollama error: HTTP {error.response.status_code}",
            status_code=502,
        ) from error

    except httpx.RequestError as error:
        raise AIProviderError(
            "Unable to connect to Ollama proxy.",
            status_code=503,
        ) from error

    except ValueError as error:
        raise AIProviderError(
            "Invalid response from Ollama.",
            status_code=502,
        ) from error
