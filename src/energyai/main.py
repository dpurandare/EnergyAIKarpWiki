"""CLI entry point / REPL loop.

Wraps the session in `async with wiki_agent:` so the KarpWiki MCP server is
started once at startup and stays connected for the whole session, then loops:
read a line, dispatch slash commands (commands.py) or run the Orchestrator via
`agents.run_agent_logged`, rendering progress (progress.py) and the final answer.
"""

from __future__ import annotations

import asyncio
import atexit
import os
import re
import time
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

try:
    import readline
except ImportError:  # pragma: no cover - readline is unix-only
    readline = None

import genai_prices
import logfire

from rich.console import Console, Group
from rich.markdown import Markdown
from rich.markup import escape
from rich.panel import Panel
from rich.rule import Rule
from rich.text import Text

from energyai.agents import (
    OrchestratorDeps,
    StepLog,
    orchestrator,
    run_agent_logged,
    wiki_agent,
)
from energyai.attachments import expand_inline_references
from energyai.banner import print_banner
from energyai.commands import SessionState, handle_command
from energyai.config import settings
from energyai.progress import render_step

_LATEX_TEXT_RE = re.compile(r"\\(?:text|mathrm)\{([^{}]*)\}")
_LATEX_ARG = r"(?:[^{}]|\{[^{}]*\})*"
_LATEX_FRAC_RE = re.compile(r"\\frac\{(" + _LATEX_ARG + r")\}\{(" + _LATEX_ARG + r")\}")
_LATEX_SQRT_RE = re.compile(r"\\sqrt\{(" + _LATEX_ARG + r")\}")
_LATEX_EXP_RE = re.compile(r"\^\{(" + _LATEX_ARG + r")\}")
_LATEX_LEFT_RIGHT_RE = re.compile(r"\\(?:left|right)")
_LATEX_DELIM_RE = re.compile(r"\\[\[\]()]")
_LATEX_SYMBOLS = {r"\times": "x", r"\cdot": "x", r"\approx": "~=", r"\le": "<=", r"\ge": ">=", r"\%": "%", r"\sum": "sum"}

_SOURCES_HEADING_RE = re.compile(r"^\s{0,3}#{0,6}\s*\*{0,2}sources\*{0,2}\s*:?\s*$", re.IGNORECASE | re.MULTILINE)
_TOOL_CALL_RE = re.compile(r"^(.*?): (\w+)\(")
_SOURCES_SKIP_TOOLS = {"ask_db_agent", "ask_wiki_agent"}
_CONFIDENCE_RE = re.compile(r"\**confidence\**:?\**\s*(\d{1,3})\s*%", re.IGNORECASE)


def _format_duration(seconds: float) -> str:
    """Format an elapsed time as "M:SS" (minutes:seconds)."""
    total = int(round(seconds))
    return f"{total // 60}:{total % 60:02d}"


def _confidence_color(pct: int) -> str:
    if pct >= 80:
        return "green"
    if pct >= 50:
        return "yellow"
    return "red"


def _model_ref(model: str) -> str:
    """Bare model id for genai_prices lookup, e.g. "openai-chat:gpt-4o" -> "gpt-4o"."""
    return model.split(":", 1)[1] if ":" in model else model


def _estimate_cost(usage) -> float | None:
    """Indicative USD cost for `usage` (input + output tokens), or None if pricing
    data isn't available for the configured model."""
    if not usage.requests:
        return None
    try:
        price = genai_prices.calc_price(usage, _model_ref(settings.model), provider_id="openai")
        return float(price.total_price)
    except Exception:
        return None


def _fallback_sources(step_log: StepLog) -> str:
    """Build a "### Sources" section from recorded tool calls, for when the model omits one."""
    lines = []
    for step in step_log.steps:
        if step["kind"] != "tool_call":
            continue
        match = _TOOL_CALL_RE.match(step["summary"])
        if not match or match.group(2) in _SOURCES_SKIP_TOOLS:
            continue
        lines.append(f"- {step['summary'].split(' -> ')[0]}")
    if not lines:
        return ""
    return "\n\n### Sources\n" + "\n".join(lines)


def clean_latex(text: str) -> str:
    """Strip common LaTeX math markup - the terminal Markdown renderer doesn't support it."""
    prev = None
    while prev != text:
        prev = text
        text = _LATEX_TEXT_RE.sub(r"\1", text)
        text = _LATEX_FRAC_RE.sub(r"(\1)/(\2)", text)
        text = _LATEX_SQRT_RE.sub(r"sqrt(\1)", text)
        text = _LATEX_EXP_RE.sub(r"^(\1)", text)
    text = _LATEX_LEFT_RIGHT_RE.sub("", text)
    for cmd, repl in _LATEX_SYMBOLS.items():
        text = text.replace(cmd, repl)
    return _LATEX_DELIM_RE.sub("", text)


async def run_turn(user_text: str, state: SessionState, console: Console) -> None:
    question = user_text

    if state.pending_attachments:
        user_text = user_text + "\n\n" + "\n\n".join(state.pending_attachments)
        state.pending_attachments.clear()

    user_text = expand_inline_references(user_text)

    if state.wiki_workspace != state.wiki_workspace_in_history:
        user_text = f"[Session note: the active wiki workspace is now '{state.wiki_workspace}'.]\n{user_text}"
        state.wiki_workspace_in_history = state.wiki_workspace

    step_log = StepLog()
    state.last_step_log = step_log
    on_step = (lambda idx, step: render_step(console, idx, step)) if state.progress_enabled else None
    deps = OrchestratorDeps(step_log=step_log, wiki_workspace=state.wiki_workspace, on_step=on_step)

    start_time = time.monotonic()
    try:
        if state.progress_enabled:
            result = await run_agent_logged(
                orchestrator, user_text, step_log, "Orchestrator", on_step=on_step,
                deps=deps, message_history=state.message_history, usage=deps.usage,
            )
        else:
            with console.status("[dim]Thinking...[/dim]"):
                result = await run_agent_logged(
                    orchestrator, user_text, step_log, "Orchestrator", on_step=on_step,
                    deps=deps, message_history=state.message_history, usage=deps.usage,
                )
    except Exception as exc:
        console.print(f"[red]Error: {exc}[/red]")
        return
    elapsed = time.monotonic() - start_time

    state.message_history = result.all_messages()
    output = clean_latex(result.output)
    if not _SOURCES_HEADING_RE.search(result.output):
        output += _fallback_sources(step_log)

    subtitle = f"Time: {_format_duration(elapsed)}"
    usage = deps.usage
    if usage.requests:
        tokens = f"Tokens: {usage.input_tokens:,} in / {usage.output_tokens:,} out"
        cost = _estimate_cost(usage)
        if cost is not None:
            tokens += f" (~${cost:.4f})"
        subtitle = f"{tokens}   {subtitle}"
    confidence_match = _CONFIDENCE_RE.search(output)
    if confidence_match:
        pct = int(confidence_match.group(1))
        subtitle = f"[{_confidence_color(pct)}]Confidence: {pct}%[/{_confidence_color(pct)}]   {subtitle}"

    console.print()
    console.print("[bold green]AI Agent>[/bold green]")
    console.print(
        Panel(
            Markdown(f"**Question:** {question}\n\n---\n\n{output}"),
            title="Final Result",
            subtitle=subtitle,
            subtitle_align="right",
            border_style="green",
            padding=(1, 2),
        )
    )


_HISTORY_FILE = Path.home() / ".energyai_history"
_HISTORY_LENGTH = 1000


def _init_history() -> None:
    """Load/save input history so console.input() supports arrow-key history across sessions."""
    if readline is None:
        return
    readline.set_history_length(_HISTORY_LENGTH)
    try:
        readline.read_history_file(_HISTORY_FILE)
    except FileNotFoundError:
        pass
    atexit.register(readline.write_history_file, _HISTORY_FILE)


_ANSI_SGR_RE = re.compile(r"(\x1b\[[0-9;]*m)")


def _input_prompt(console: Console, markup_text: str) -> str:
    """Render `markup_text` to an ANSI string suitable for input()'s `prompt` arg."""
    with console.capture() as capture:
        console.print(markup_text, end="")
    rendered = capture.get()
    if readline is not None:
        rendered = _ANSI_SGR_RE.sub(r"\001\1\002", rendered)
    return rendered


async def main() -> None:
    logfire.configure(send_to_logfire="if-token-present")
    logfire.instrument_pydantic_ai()
    _init_history()
    console = Console()
    print_banner()
    state = SessionState()
    session_content = Group(
        Text.from_markup("[bold]Energy AI[/bold] - multi-agent assistant for the GJ01 hybrid plant."),
        Text.from_markup("[dim]Interactive orchestration for diagnostics, KarpWiki domain lookup, and physics analysis.[/dim]"),
        Rule(style="cyan"),
        Text.from_markup("[bold]INFO[/bold]"),
        Text.from_markup("[dim]/help[/dim]   Show available commands"),
        Text.from_markup("[dim]/skills[/dim] Show example questions"),
        Text.from_markup("[dim]/exit[/dim]   Quit the session"),
    )
    console.print(Panel(session_content, title="Session", border_style="cyan"))

    with open(os.devnull, "w", encoding="utf-8") as null_stream:
        with redirect_stdout(null_stream), redirect_stderr(null_stream):
            await wiki_agent.__aenter__()

    try:
        startup_info_text = (
            f"[dim]INFO KarpWiki MCP Server ready (stdio)[/dim]\n"
            f"[dim]INFO Database: {escape(settings.karpwiki_database_url.split('@')[-1] if '@' in settings.karpwiki_database_url else settings.karpwiki_database_url)}[/dim]\n"
            f"[dim]INFO Object Store: {escape(settings.karpwiki_object_store_url)}[/dim]\n"
            f"[dim]INFO Active Wiki Workspace: {escape(state.wiki_workspace)}[/dim]"
        )
        console.print(Panel(startup_info_text, title="Startup INFO", border_style="cyan"))

        while state.running:
            try:
                console.print(Rule(style="cyan", characters="━"))
                user_text = input(_input_prompt(console, "\n[bold cyan]You>[/bold cyan] "))
            except (EOFError, KeyboardInterrupt):
                break

            user_text = user_text.strip()
            if not user_text:
                continue
            if user_text.startswith("/"):
                await handle_command(user_text, state, console)
                continue

            await run_turn(user_text, state, console)
    finally:
        await wiki_agent.__aexit__(None, None, None)

    console.print("[dim]Goodbye.[/dim]")


def cli() -> None:
    asyncio.run(main())


if __name__ == "__main__":
    cli()
