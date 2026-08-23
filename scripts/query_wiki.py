#!/usr/bin/env python3
"""Query KarpWiki directly via the CLI."""

import argparse
import asyncio
import sys
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel

from energyai.agents import wiki_agent
from energyai.config import settings
from energyai.wiki_tools import _get_mcp_env
from fastmcp.client import Client, StdioTransport


async def search_raw(query: str, workspace: str = "energy", limit: int = 5):
    """Direct lexical search on KarpWiki without LLM synthesis."""
    console = Console()
    console.print(f"[dim]Searching KarpWiki (workspace: '{workspace}') for: '{query}'...[/dim]\n")
    
    client = Client(
        StdioTransport(
            command=settings.karpwiki_python,
            args=["-m", "karpwiki.mcp_server"],
            env=_get_mcp_env(),
        )
    )
    async with client:
        result = await client.call_tool("wiki_search", {"q": query, "workspace_id": [workspace], "limit": limit})
        for c in result.content:
            if hasattr(c, "text"):
                console.print(c.text)


async def query_wiki_agent(prompt: str, workspace: str = "energy"):
    """Query the Wiki Agent to search KarpWiki and synthesize a cited answer."""
    console = Console()
    console.print(f"[dim]Asking Wiki Agent (workspace: '{workspace}')...[/dim]\n")
    
    formatted_prompt = f"[wiki workspace: {workspace}]\n{prompt}"
    async with wiki_agent:
        result = await wiki_agent.run(formatted_prompt)
        console.print(
            Panel(
                Markdown(result.output),
                title="KarpWiki Result",
                border_style="green",
                padding=(1, 2),
            )
        )


def main():
    parser = argparse.ArgumentParser(description="Query KarpWiki knowledge base")
    parser.add_argument("query", help="Question or search query")
    parser.add_argument("--workspace", "-w", default="energy", help="Workspace ID (default: energy)")
    parser.add_argument("--raw", "-r", action="store_true", help="Perform raw lexical search without LLM synthesis")
    parser.add_argument("--limit", "-l", type=int, default=5, help="Number of search results for raw search")
    args = parser.parse_args()

    if args.raw:
        asyncio.run(search_raw(args.query, workspace=args.workspace, limit=args.limit))
    else:
        asyncio.run(query_wiki_agent(args.query, workspace=args.workspace))


if __name__ == "__main__":
    main()
