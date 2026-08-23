"""Shared interface over KarpWiki MCP backend.

Exposes KarpWiki tools to the Wiki Agent as a Pydantic AI `MCPToolset`
(FastMCP `StdioTransport`) connecting to `karpwiki.mcp_server`.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

from fastmcp.client import Client, StdioTransport
from pydantic_ai.mcp import MCPToolset
from pydantic_ai.toolsets import AbstractToolset
from pydantic_ai.toolsets.wrapper import WrapperToolset

from energyai.config import settings

_UNSAFE_QUERY_CHARS = re.compile(r"[^\w\s]+")


class SanitizeSearchToolset(WrapperToolset):
    """Wraps a wiki toolset, sanitizing the `q` or `query` arg of search tool calls."""

    async def call_tool(self, name, tool_args, ctx, tool):
        if isinstance(tool_args, dict):
            for key in ("q", "query"):
                query = tool_args.get(key)
                if isinstance(query, str):
                    sanitized = _UNSAFE_QUERY_CHARS.sub(" ", query).strip()
                    if sanitized and sanitized != query:
                        tool_args = {**tool_args, key: sanitized}
        return await super().call_tool(name, tool_args, ctx, tool)


def _get_mcp_env() -> dict[str, str]:
    env = os.environ.copy()
    env["KARPWIKI_DATABASE_URL"] = settings.karpwiki_database_url
    env["KARPWIKI_CELERY_BROKER_URL"] = settings.karpwiki_celery_broker_url
    env["KARPWIKI_OBJECT_STORE_URL"] = settings.karpwiki_object_store_url
    env["KARPWIKI_MCP_USER"] = settings.karpwiki_mcp_user
    env["KARPWIKI_MCP_GROUPS"] = settings.karpwiki_mcp_groups
    if settings.openai_api_key:
        env["OPENAI_API_KEY"] = settings.openai_api_key
    return env


def get_wiki_toolset() -> AbstractToolset:
    """Return the MCP toolset for the KarpWiki server."""
    return MCPToolset(
        StdioTransport(
            command=settings.karpwiki_python,
            args=["-m", "karpwiki.mcp_server"],
            env=_get_mcp_env(),
        )
    )


def _result_text(result: Any) -> str:
    if hasattr(result, "content") and isinstance(result.content, list):
        return "\n".join(c.text for c in result.content if hasattr(c, "text"))
    return str(result)


async def upload_document(path: str, workspace_id: str | None = None) -> dict[str, Any]:
    """Submit a local document to KarpWiki (`/wiki upload`, mapped to `wiki_submit`)."""
    file_path = Path(path)
    if not file_path.is_file():
        raise FileNotFoundError(f"File not found: {path}")

    text = file_path.read_text(errors="replace")
    client = Client(
        StdioTransport(
            command=settings.karpwiki_python,
            args=["-m", "karpwiki.mcp_server"],
            env=_get_mcp_env(),
        )
    )
    async with client:
        result = await client.call_tool("wiki_submit", {"text": text})
    return {"karpwiki": _result_text(result)}


async def list_workspaces() -> list[dict[str, Any]]:
    """List available workspaces in KarpWiki."""
    client = Client(
        StdioTransport(
            command=settings.karpwiki_python,
            args=["-m", "karpwiki.mcp_server"],
            env=_get_mcp_env(),
        )
    )
    async with client:
        result = await client.call_tool("wiki_list_workspaces", {})
    return result.content if hasattr(result, "content") else []
