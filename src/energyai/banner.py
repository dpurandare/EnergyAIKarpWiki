#!/usr/bin/env python3
import pyfiglet
from rich.console import Console
from rich.rule import Rule
from rich.text import Text


def _gradient_color(t: float) -> tuple[int, int, int]:
    """Blue (t=0) → purple (t=0.5) → pink (t=1)."""
    r = int(80  + t * 175)
    g = int(120 - t * 60)
    b = int(255 - t * 105)
    return r, g, b


def _render_gradient_block(lines: list[str], console: Console, global_width: int, offset: int = 0) -> None:
    """Print ASCII art lines with a horizontal gradient mapped to global_width."""
    for line in lines:
        text = Text()
        for col, ch in enumerate(line):
            t = (offset + col) / global_width
            r, g, b = _gradient_color(min(t, 1.0))
            text.append(ch, style=f"bold rgb({r},{g},{b})")
        console.print(text, end="\n")


def print_banner() -> None:
    console = Console(soft_wrap=True)

    art = pyfiglet.figlet_format("EnergyAI", font="dos_rebel", width=200).splitlines()
    global_width = max(len(l) for l in art)

    _render_gradient_block(art, console, global_width, offset=0)

    # Subtitle
    subtitle = "⚡  Intelligent Energy Management — Powered by AI  ⚡"
    text = Text()
    for col, ch in enumerate(subtitle):
        t = col / len(subtitle)
        r, g, b = _gradient_color(t)
        text.append(ch, style=f"bold rgb({r},{g},{b})")
    console.print()
    console.print(text, justify="center")
    console.print(Rule(style="bold rgb(160,90,210)"))


if __name__ == "__main__":
    print_banner()
