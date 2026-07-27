"""LLM utility functions for handling non-standard API responses.

Some API gateways (e.g. model-gateway.shuwenda.icu) return responses
using 'delta' (streaming format) instead of 'message' for non-streaming
calls. This module normalizes the response so the rest of the codebase
can access `message.content` and `message.tool_calls` consistently.
"""

import json
from types import SimpleNamespace
from typing import Any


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
    # Standard format: message.content
    if choice.message is not None:
        return choice.message.content or ""
    # Non-standard format: delta.content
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
