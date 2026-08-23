"""Web search fallback (Decision #4: no-API-key library)."""

from __future__ import annotations

from ddgs import DDGS


def web_search(query: str, max_results: int = 5) -> list[dict]:
    """Search the public web via DuckDuckGo (no API key required).

    Use this only when the wiki knowledge bases do not have enough information
    to answer the question. Per Instructions.txt, any information taken from
    these results must be clearly disclosed to the user as coming from the web,
    not from the wiki knowledge bases.
    """
    results = DDGS().text(query, max_results=max_results)
    return [
        {"title": r.get("title"), "url": r.get("href"), "snippet": r.get("body")}
        for r in results
    ]
