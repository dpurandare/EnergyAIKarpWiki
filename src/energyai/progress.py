"""Live progress rendering and `/details` (plan.md §5.1).

`render_step` is passed as the `on_step` callback to `agents.run_agent_logged`
when progress reporting is enabled, printing each step as a single collapsed
line as soon as it completes. `render_details` implements `/details [n]`,
showing the full recorded args/result for step `n` of the last run.
"""

from __future__ import annotations

from typing import Any

from rich.console import Console
from rich.pretty import Pretty

from energyai.agents import StepLog

_ICONS = {"start": "[dim]o[/dim]", "text": "[dim]o[/dim]", "tool_call": "[green]⏺[/green]"}


def render_step(console: Console, index: int, step: dict[str, Any]) -> None:
    """Print one collapsed progress line for `step` (1-based `index` in its StepLog)."""
    icon = _ICONS.get(step["kind"], "[green]⏺[/green]")
    suffix = f"  [dim](/details {index})[/dim]" if step["detail"] is not None else ""
    console.print(f"{icon} [dim]{step['summary']}[/dim]{suffix}")


def render_details(console: Console, step_log: StepLog, n: int | None) -> None:
    """Implement `/details [n]`: show the full args/result for step `n` (or the last step)."""
    if not step_log.steps:
        console.print("[dim]No steps recorded yet.[/dim]")
        return
    index = n if n is not None else len(step_log.steps)
    if not (1 <= index <= len(step_log.steps)):
        console.print(f"[red]No step {index} (this run has steps 1-{len(step_log.steps)}).[/red]")
        return
    step = step_log.steps[index - 1]
    console.print(f"[bold]Step {index}[/bold] ({step['agent']}): {step['summary']}")
    if step["detail"] is not None:
        console.print(Pretty(step["detail"]))
