"""LLM utility functions for handling non-standard API responses.

Some API gateways (e.g. model-gateway.shuwenda.icu) return responses
using 'delta' (streaming format) instead of 'message' for non-streaming
calls. This module normalizes the response so the rest of the codebase
can access `message.content` and `message.tool_calls` consistently.

Also provides retry and timeout helpers for robust LLM calls.
"""

import asyncio
import json
import logging
from types import SimpleNamespace
from typing import Any

import httpx
from openai import (
    APIError,
    APIConnectionError,
    APITimeoutError,
    AsyncOpenAI,
    RateLimitError,
)
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

logger = logging.getLogger(__name__)

# --- Retry configuration ---

RETRYABLE_ERRORS = (
    APIError,
    APITimeoutError,
    RateLimitError,
    APIConnectionError,
    asyncio.TimeoutError,
)

LLM_TIMEOUT = httpx.Timeout(120.0, connect=15.0)
MAX_RETRIES = 3
RETRY_MIN_WAIT = 1
RETRY_MAX_WAIT = 30


def create_async_client(api_key: str, base_url: str | None = None) -> AsyncOpenAI:
    """Create an AsyncOpenAI client with sensible timeouts."""
    kwargs: dict[str, Any] = {
        "api_key": api_key,
        "timeout": LLM_TIMEOUT,
        "max_retries": 0,  # we handle retries ourselves
    }
    if base_url:
        kwargs["base_url"] = base_url
    return AsyncOpenAI(**kwargs)


async def call_llm(client: AsyncOpenAI, **kwargs: Any) -> Any:
    """Call LLM with retry on transient errors (rate limits, network, 5xx).

    Usage:
        resp = await call_llm(client, model="gpt-4o", messages=[...])
    """

    @retry(
        stop=stop_after_attempt(MAX_RETRIES),
        wait=wait_exponential(multiplier=1, min=RETRY_MIN_WAIT, max=RETRY_MAX_WAIT),
        retry=retry_if_exception_type(RETRYABLE_ERRORS),
        before_sleep=lambda retry_state: logger.warning(
            "LLM call failed (attempt %d/%d): %s — retrying in %.1fs",
            retry_state.attempt_number,
            MAX_RETRIES,
            retry_state.outcome.exception() if retry_state.outcome else "unknown",
            retry_state.next_action.sleep if retry_state.next_action else 0,
        ),
    )
    async def _call() -> Any:
        return await client.chat.completions.create(**kwargs)

    return await _call()


# --- Response normalization ---


def _build_message_obj(delta: dict) -> SimpleNamespace:
    """Build a message-like object from a delta dict."""
    tool_calls = []
    raw_tool_calls = delta.get("tool_calls") or []
    for tc in raw_tool_calls:
        fn_data = tc.get("function", {})
        tool_calls.append(SimpleNamespace(
            id=tc.get("id", ""),
            function=SimpleNamespace(
                name=fn_data.get("name", ""),
                arguments=json.dumps(fn_data.get("arguments", {}))
                if isinstance(fn_data.get("arguments"), dict)
                else (fn_data.get("arguments", "") or "{}"),
            ),
        ))

    return SimpleNamespace(
        content=delta.get("content"),
        role=delta.get("role", "assistant"),
        tool_calls=tool_calls or None,
    )


def get_content(resp: Any) -> str:
    """Extract message content from a chat completion response.

    Handles both standard OpenAI format (message.content) and
    non-standard gateways that use delta.content instead.
    """
    choice = resp.choices[0]
    if choice.message is not None:
        return choice.message.content or ""
    if choice.delta and choice.delta.get("content"):
        return choice.delta["content"]
    return ""


def get_message(resp: Any) -> SimpleNamespace:
    """Extract a normalized message object from a chat completion response.

    Always returns an object with .content, .role, and .tool_calls attributes,
    whether the gateway uses 'message' (standard) or 'delta' (non-standard).
    """
    choice = resp.choices[0]
    if choice.message is not None:
        return choice.message
    return _build_message_obj(choice.delta or {})
