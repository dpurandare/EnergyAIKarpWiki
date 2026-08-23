"""Slash-command parsing & handlers.

Slash commands are handled directly by the REPL loop (main.py) - they mutate
`SessionState` or queue attachment text for the next message, and never reach
the Orchestrator.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from rich.console import Console
from rich.table import Table

from energyai.agents import StepLog
from energyai.attachments import fetch_url, read_file
from energyai.config import settings
from energyai.progress import render_details
from energyai.wiki_tools import list_workspaces, upload_document

COMMANDS: dict[str, str] = {
    "/help": "List available slash commands",
    "/progress on|off": "Toggle live progress reporting (default: on)",
    "/details [n]": "Show full details for step n of the last run (or the most recent step)",
    "/read <path>": "Read a local file and attach its content to the next message",
    "/fetch <url>  (alias /browse)": "Fetch a web page and attach its text content to the next message",
    "/wiki [workspace_id|all]": "Set active wiki workspace for the Wiki Agent (default: all)",
    "/wiki list": "List available workspaces in KarpWiki",
    "/wiki upload <path> [workspace_id]": "Submit a local document to KarpWiki",
    "/skills": "Show the Five Skills and example questions",
    "/reset": "Clear conversation history, start fresh",
    "/retries <n>": "Change the retry count for this session",
    "/exit, /quit": "Exit the application",
}

SKILLS: list[tuple[str, str, str]] = [
    (
        "1. SCADA QC + KPI Engine",
        "PLF, CUF, availability, specific yield, MTBF/MTTR",
        "What was the Plant Load Factor for GJ01 in March 2024?",
    ),
    (
        "2. Power Curve Deviation Analysis",
        "Compare a turbine's output against its reference power curve",
        "How does turbine T001's power curve compare to the reference curve in 2024?",
    ),
    (
        "3. Availability + Loss Attribution",
        "IEC 61400-26 downtime/loss categories",
        "Break down downtime by category for GJ01-WIND in 2024.",
    ),
    (
        "4. Curtailment Quantification + Hybrid POI",
        "Curtailment volumes and financial impact at the shared POI",
        "How much energy was curtailed at GJ01 in 2024, and what was the financial impact?",
    ),
    (
        "5. Automated MIS/DGR Reports",
        "Daily/weekly/monthly performance summaries",
        "Generate a daily generation report for GJ01 on 2024-06-15.",
    ),
]


@dataclass
class SessionState:
    progress_enabled: bool = field(default_factory=lambda: settings.show_progress)
    wiki_workspace: str = "all"
    wiki_workspace_in_history: str = "all"
    message_history: list = field(default_factory=list)
    last_step_log: StepLog = field(default_factory=StepLog)
    pending_attachments: list[str] = field(default_factory=list)
    running: bool = True


async def handle_command(text: str, state: SessionState, console: Console) -> None:
    """Parse and execute a slash command, mutating `state` / printing to `console`."""
    parts = text.strip().split(maxsplit=2)
    cmd = parts[0].lower()

    if cmd == "/help":
        _show_help(console)
    elif cmd in ("/exit", "/quit"):
        state.running = False
    elif cmd == "/reset":
        state.message_history.clear()
        state.wiki_workspace_in_history = state.wiki_workspace
        console.print("[dim]Conversation history cleared.[/dim]")
    elif cmd == "/progress":
        _set_progress(parts, state, console)
    elif cmd == "/details":
        n = int(parts[1]) if len(parts) > 1 and parts[1].lstrip("-").isdigit() else None
        render_details(console, state.last_step_log, n)
    elif cmd == "/retries":
        _set_retries(parts, console)
    elif cmd == "/wiki":
        await _handle_wiki(parts, state, console)
    elif cmd == "/read":
        _handle_read(parts, state, console)
    elif cmd in ("/fetch", "/browse"):
        _handle_fetch(parts, state, console)
    elif cmd == "/skills":
        _show_skills(console)
    else:
        console.print(f"[red]Unknown command: {cmd}[/red]. Type /help for a list of commands.")


def _show_help(console: Console) -> None:
    table = Table(title="Slash Commands")
    table.add_column("Command", style="cyan")
    table.add_column("Description")
    for cmd, desc in COMMANDS.items():
        table.add_row(cmd, desc)
    console.print(table)


def _show_skills(console: Console) -> None:
    table = Table(title="Five Skills")
    table.add_column("Skill")
    table.add_column("Covers")
    table.add_column("Example question")
    for name, covers, example in SKILLS:
        table.add_row(name, covers, example)
    console.print(table)


def _set_progress(parts: list[str], state: SessionState, console: Console) -> None:
    if len(parts) < 2 or parts[1].lower() not in ("on", "off"):
        console.print("Usage: /progress on|off")
        return
    state.progress_enabled = parts[1].lower() == "on"
    console.print(f"[dim]Progress reporting {'enabled' if state.progress_enabled else 'disabled'}.[/dim]")


def _set_retries(parts: list[str], console: Console) -> None:
    if len(parts) < 2 or not parts[1].isdigit():
        console.print("Usage: /retries <n>")
        return
    settings.max_retries = int(parts[1])
    console.print(f"[dim]Retry count set to {settings.max_retries}.[/dim]")


async def _handle_wiki(parts: list[str], state: SessionState, console: Console) -> None:
    if len(parts) >= 2 and parts[1].lower() == "upload":
        await _handle_wiki_upload(parts, console)
        return

    if len(parts) >= 2 and parts[1].lower() == "list":
        await _handle_wiki_list(console)
        return

    if len(parts) < 2:
        console.print(f"[dim]Active wiki workspace: '{state.wiki_workspace}'[/dim]")
        console.print("Usage: /wiki <workspace_id|all>, /wiki list, or /wiki upload <path> [workspace_id]")
        return

    target = parts[1].strip()
    state.wiki_workspace = target
    console.print(f"[dim]Active wiki workspace set to '{state.wiki_workspace}'.[/dim]")


async def _handle_wiki_list(console: Console) -> None:
    console.print("[dim]Querying KarpWiki workspaces...[/dim]")
    try:
        results = await list_workspaces()
        console.print(f"[green]Workspaces:[/green] {results}")
    except Exception as exc:
        console.print(f"[red]Could not list workspaces: {exc}[/red]")


async def _handle_wiki_upload(parts: list[str], console: Console) -> None:
    rest = parts[2].split() if len(parts) > 2 else []
    if not rest:
        console.print("Usage: /wiki upload <path> [workspace_id]")
        return
    path = rest[0]
    workspace = rest[1] if len(rest) > 1 else None
    if not Path(path).is_file():
        console.print(f"[red]File not found: {path}[/red]")
        return
    console.print(f"[dim]Uploading {path} to KarpWiki...[/dim]")
    try:
        results = await upload_document(path, workspace)
    except Exception as exc:
        console.print(f"[red]Upload failed: {exc}[/red]")
        return
    for backend, message in results.items():
        console.print(f"[green]{backend}:[/green] {message}")


def _handle_read(parts: list[str], state: SessionState, console: Console) -> None:
    if len(parts) < 2:
        console.print("Usage: /read <path>")
        return
    path = parts[1]
    try:
        block = read_file(path)
    except OSError as exc:
        console.print(f"[red]Could not read {path}: {exc}[/red]")
        return
    state.pending_attachments.append(block)
    console.print(f"[dim]Attached {path} to your next message.[/dim]")


def _handle_fetch(parts: list[str], state: SessionState, console: Console) -> None:
    if len(parts) < 2:
        console.print("Usage: /fetch <url>")
        return
    url = parts[1]
    try:
        block = fetch_url(url)
    except Exception as exc:
        console.print(f"[red]Could not fetch {url}: {exc}[/red]")
        return
    state.pending_attachments.append(block)
    console.print(f"[dim]Attached {url} to your next message.[/dim]")
