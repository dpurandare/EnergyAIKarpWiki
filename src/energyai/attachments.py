"""File read & web fetch attachments (plan.md §5.3/§5.4).

`/read` and `/fetch`/`/browse` (handled in commands.py) and inline `@<path>`
file references / bare URLs (`expand_inline_references`, called from main.py
before sending a message to the Orchestrator) all produce the same labeled
attachment blocks, size-capped so a large file/page can't blow out the
context.
"""

from __future__ import annotations

import re
from pathlib import Path

import httpx
from bs4 import BeautifulSoup

MAX_ATTACHMENT_CHARS = 50_000

_FILE_REF_RE = re.compile(r"@(\S+)")
_URL_RE = re.compile(r"https?://\S+")


def _truncate(text: str) -> str:
    if len(text) <= MAX_ATTACHMENT_CHARS:
        return text
    omitted = len(text) - MAX_ATTACHMENT_CHARS
    return f"{text[:MAX_ATTACHMENT_CHARS]}\n[... truncated, {omitted} more characters]"


def read_file(path: str) -> str:
    """Read a local text file (size-capped) as a labeled attachment block."""
    text = Path(path).expanduser().read_text(errors="replace")
    return f"[Attached file: {path}]\n{_truncate(text)}\n[End attached file]"


def fetch_url(url: str) -> str:
    """Fetch `url` and extract its readable text (size-capped) as a labeled attachment block."""
    response = httpx.get(url, timeout=15, follow_redirects=True)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    for tag in soup(["script", "style"]):
        tag.decompose()
    text = " ".join(soup.get_text(separator=" ").split())
    return f"[Fetched URL: {url}]\n{_truncate(text)}\n[End fetched content]"


def expand_inline_references(text: str) -> str:
    """Append attachment blocks for any `@<path>` file references or bare URLs in `text`.

    A token that doesn't resolve to a real file/URL is left as plain text
    (no error) - per plan.md §5.4.
    """
    blocks = []
    for match in _FILE_REF_RE.finditer(text):
        path = Path(match.group(1)).expanduser()
        if path.is_file():
            try:
                blocks.append(read_file(str(path)))
            except OSError:
                pass
    for url in _URL_RE.findall(text):
        try:
            blocks.append(fetch_url(url))
        except httpx.HTTPError:
            pass
    if not blocks:
        return text
    return text + "\n\n" + "\n\n".join(blocks)
