"""Retry/fault-tolerance helper (Instructions.txt #24-27, plan.md "Fault Tolerance").

Wraps tool calls (DB query, wiki search/read, web search, physics analysis) so
transient failures are retried up to `settings.max_retries` times (default 3).
On exhaustion, returns a structured failure dict instead of raising, so the
calling agent can report exactly what was tried and why it failed.
"""

from __future__ import annotations

import asyncio
import functools
import inspect

from pydantic_ai.toolsets.wrapper import WrapperToolset

from energyai.config import settings


async def retry_call(func, *args, max_retries: int | None = None, label: str | None = None, **kwargs):
    """Call `func` (sync or async), retrying on exception up to `max_retries` times.

    On final failure, returns `{"tool_error": True, "tool": ..., "attempts": ...,
    "error": ...}` instead of raising.
    """
    attempts = max_retries if max_retries is not None else settings.max_retries
    last_error: Exception | None = None
    for attempt in range(1, attempts + 1):
        try:
            result = func(*args, **kwargs)
            if inspect.isawaitable(result):
                result = await result
            return result
        except Exception as exc:  # reported to the agent, not raised
            last_error = exc
            if attempt < attempts:
                await asyncio.sleep(0.5 * attempt)
    return {
        "tool_error": True,
        "tool": label or getattr(func, "__name__", str(func)),
        "attempts": attempts,
        "error": str(last_error),
    }


def with_retry(fn):
    """Wrap a plain tool function so its calls go through `retry_call`.

    Uses `functools.wraps` so Pydantic AI's tool-schema generation still sees
    `fn`'s original signature and docstring via `__wrapped__`.
    """

    @functools.wraps(fn)
    async def wrapper(*args, **kwargs):
        return await retry_call(fn, *args, **kwargs, label=fn.__name__)

    return wrapper


class RetryToolset(WrapperToolset):
    """Wraps an MCP toolset so each tool call goes through `retry_call`."""

    async def call_tool(self, name, tool_args, ctx, tool):
        return await retry_call(super().call_tool, name, tool_args, ctx, tool, label=name)
