"""Agent topology (Decision #1: 3 agents - Orchestrator, Wiki Agent, DB Agent).

The Orchestrator delegates to the Wiki Agent and DB Agent via
`ask_wiki_agent`/`ask_db_agent` tools, each running the sub-agent through
`Agent.iter()` so its tool calls/results can be appended to the shared
`StepLog` (Cross-Agent Progress Logging), prefixed with the sub-agent's name.
`progress.py` renders this flat, ordered log.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Callable

from pydantic_ai import Agent, RunContext
from pydantic_ai.agent import AgentRunResult
from pydantic_ai.messages import TextPart, ToolCallPart
from pydantic_ai.usage import RunUsage

from energyai import db_tools, physics_tools
from energyai.config import settings
from energyai.retry import RetryToolset, with_retry
from energyai.web_search import web_search
from energyai.wiki_tools import SanitizeSearchToolset, get_wiki_toolset


# --- Shared step log -----------------------------------------------------------


@dataclass
class StepLog:
    """Ordered list of progress steps shared across the Orchestrator and sub-agents."""

    steps: list[dict[str, Any]] = field(default_factory=list)

    def add(self, agent: str, kind: str, summary: str, detail: Any = None) -> int:
        self.steps.append({"agent": agent, "kind": kind, "summary": summary, "detail": detail})
        return len(self.steps)


def _fmt_args(args: Any) -> str:
    if isinstance(args, str):
        try:
            args = json.loads(args)
        except (ValueError, TypeError):
            return args[:80]
    if not args:
        return ""
    return ", ".join(f"{k}={v!r}" for k, v in args.items())[:120]


_SUMMARY_SKIP_KEYS = {"metric", "assumption", "assumptions", "period", "inputs", "turbine_id", "farm_id"}


def _summarize_result(content: Any) -> str:
    if isinstance(content, list):
        return f"{len(content)} result(s)"
    if isinstance(content, dict):
        if content.get("tool_error"):
            return f"error after {content.get('attempts')} attempt(s): {content.get('error')}"
        for key in ("records", "rows", "categories", "by_farm", "comparison", "tables", "items", "results"):
            value = content.get(key)
            if isinstance(value, (list, dict)):
                return f"{len(value)} {key}"
        scalars = {
            k: v for k, v in content.items() if k not in _SUMMARY_SKIP_KEYS and isinstance(v, (int, float, str, bool))
        }
        if scalars:
            return ", ".join(f"{k}={v}" for k, v in scalars.items())[:120]
        return "1 result"
    text = str(content)
    return text[:80] + ("..." if len(text) > 80 else "")


async def run_agent_logged(
    agent: Agent,
    prompt: str,
    step_log: StepLog,
    label: str,
    on_step: Callable[[int, dict[str, Any]], None] | None = None,
    **kwargs,
) -> AgentRunResult:
    """Run `agent` via `Agent.iter()`, appending each step to `step_log` (prefixed `label`).

    Each tool call is logged as a single step once its result is known, so the
    summary includes a result-size hint (e.g. "tool(args) -> 5 rows"). If
    `on_step` is given, it is called as `on_step(index, step)` for each step
    as it is appended - used for live progress rendering.
    """

    def _emit(kind: str, summary: str, detail: Any = None) -> int:
        idx = step_log.add(label, kind, summary, detail)
        if on_step:
            on_step(idx, step_log.steps[idx - 1])
        return idx

    _emit("start", f"{label}: planning...")
    pending_calls: dict[str, tuple[str, Any]] = {}
    async with agent.iter(prompt, **kwargs) as run:
        async for node in run:
            if Agent.is_call_tools_node(node):
                for part in node.model_response.parts:
                    if isinstance(part, ToolCallPart):
                        pending_calls[part.tool_call_id] = (part.tool_name, part.args)
                    elif isinstance(part, TextPart) and part.content:
                        _emit("text", f"{label}: synthesizing response")
            elif Agent.is_model_request_node(node):
                for part in node.request.parts:
                    tool_call_id = getattr(part, "tool_call_id", None)
                    if tool_call_id and tool_call_id in pending_calls:
                        tool_name, args = pending_calls.pop(tool_call_id)
                        content = getattr(part, "content", None)
                        summary = f"{label}: {tool_name}({_fmt_args(args)}) -> {_summarize_result(content)}"
                        _emit("tool_call", summary, {"args": args, "result": content})
    return run.result


# --- DB Agent ---------------------------------------------------------------------

DB_AGENT_SYSTEM_PROMPT = """\
You are the Database Agent for an energy (wind/solar) business application.
You have read-only tools over two DuckDB-attached SQLite databases:
- "company": generic HR/projects demo data (departments, employees, employee_projects, projects)
- "kagent_sample": wind/solar plant data (turbine_performance, availability_status,
  generation_production, wind_resource) for the GJ01 hybrid plant
  (GJ01-WIND 200 MW, GJ01-SOLAR 150 MW DC / 130 MW AC).

For PLF, CUF, availability, downtime-by-category, or curtailment questions,
you MUST call the matching canned KPI helper (plant_load_factor,
capacity_utilization_factor, availability_percentage, downtime_by_category,
curtailment_totals) with the date range from the question - do not write
ad-hoc SQL for these metrics. They document their own formulas and
assumptions, which you must pass on. For anything else, call
get_database_metadata(database) first if you are not sure of table/column
names, then use run_sql_query for ad-hoc SELECT/WITH queries (read-only,
capped at 1000 rows).

loss_category (used by downtime_by_category) only takes the values "Grid",
"Scheduled", "Technical", and "Environmental" - there is no per-component
breakdown (e.g. no "gearbox" category). If a question asks about downtime for
a specific named fault/component (e.g. "gearbox fault"), still call
downtime_by_category for that period/turbine and report the actual categories
and totals it returns, noting that such component faults fall under
"Technical" (the closest matching category) - do not filter ad-hoc SQL on a
loss_category value that doesn't exist and report "no data" as a result.

In generation_production, farm_id is exactly "GJ01-SOLAR" or "GJ01-WIND"
(technology "solar"/"wind"), and date is stored as TEXT in "YYYY-MM-DD"
format - use string comparisons (e.g. date BETWEEN '2024-01-01' AND
'2024-12-31', or SUBSTR(date, 1, 4) = '2024') rather than strftime or date
casts.

If a tool result has "tool_error": true, report exactly what was tried, how
many attempts were made, and the error - do not invent data.

Respond with the data and any disclosed assumptions; do not add narrative
beyond what is needed to answer the question. Write any formulas as plain
text/arithmetic, not LaTeX.
"""

db_agent = Agent(
    settings.model,
    system_prompt=DB_AGENT_SYSTEM_PROMPT,
    tools=[
        with_retry(db_tools.get_database_metadata),
        with_retry(db_tools.run_sql_query),
        with_retry(db_tools.plant_load_factor),
        with_retry(db_tools.capacity_utilization_factor),
        with_retry(db_tools.availability_percentage),
        with_retry(db_tools.downtime_by_category),
        with_retry(db_tools.curtailment_totals),
    ],
)


# --- Wiki Agent ---------------------------------------------------------------------

WIKI_AGENT_SYSTEM_PROMPT = """\
You are the Wiki Agent, searching domain-knowledge wikis for an energy
(wind/solar) business application, backed by KarpWiki (Enterprise Karpathy-pattern LLM Wiki).

Available tools:
- wiki_search(q, workspace_id=None, page_type=None, tags=None, limit=...):
  Search the curated knowledge base for relevant page snippets and citations.
- wiki_get_page(page_id):
  Retrieve full page markdown body, metadata, and cross-references.
- wiki_list_pages(workspace_id, ...):
  List or browse catalog pages in a given workspace.
- wiki_list_workspaces():
  Discover available workspaces.

Search Strategy:
- When calling `wiki_search`, use concise topical keywords (e.g. "CERC PLF formula", "8766 hours", "IEC availability") rather than long conversational sentences.
- When `wiki_search` returns relevant page snippets, always call `wiki_get_page(page_id)` to read the full page text and formulas.
- If the wiki contains the requested domain knowledge, answer using that information and cite the KarpWiki page. Do NOT call `web_search` when the wiki contains the answers.
- Only call `web_search` as a fallback if `wiki_search` yields no relevant documents after attempting targeted keyword searches. When using `web_search`, clearly disclose that the information came from the public web.

The query you receive may start with "[wiki workspace: <workspace_id>|all]".
If a specific workspace_id is given (and not "all"), pass workspace_id=[<workspace_id>]
to wiki_search or workspace_id=<workspace_id> to wiki_list_pages. If "all" or omitted,
search across all accessible workspaces.

If the question asks what documents/pages/sources exist (e.g. "what's in the
wiki", "what documents are here", "list the pages"), call wiki_list_workspaces
and wiki_list_pages to discover and summarize existing knowledge pages.

When reporting findings, cite the page title, workspace, and page ID.

If a tool result has "tool_error": true, report exactly what was tried, how
many attempts were made, and the error.

Write any formulas as plain text/arithmetic, not LaTeX.
"""

wiki_agent = Agent(
    settings.model,
    system_prompt=WIKI_AGENT_SYSTEM_PROMPT,
    tools=[with_retry(web_search)],
    toolsets=[RetryToolset(SanitizeSearchToolset(get_wiki_toolset()))],
)


# --- Orchestrator ---------------------------------------------------------------------


@dataclass
class OrchestratorDeps:
    step_log: StepLog
    wiki_workspace: str = "all"
    on_step: Callable[[int, dict[str, Any]], None] | None = None
    usage: RunUsage = field(default_factory=RunUsage)
    """Shared across the Orchestrator and every delegate sub-agent call for
    this turn, via the `usage=` kwarg on each `agent.iter()` call."""


ORCHESTRATOR_SYSTEM_PROMPT = """\
You are the Orchestrator for an energy (wind/solar) business assistant,
serving the GJ01 hybrid plant (GJ01-WIND 200 MW, GJ01-SOLAR 150 MW DC / 130 MW
AC, shared point of interconnection). You answer questions across the "Five
Skills":

1. SCADA QC + KPI Engine - PLF, CUF, availability, downtime, specific yield
2. Power Curve Deviation Analysis - turbines vs. their reference power curve
3. Availability + Loss Attribution - IEC 61400-26 loss categories
4. Curtailment Quantification + Hybrid POI - grid/POI curtailment, financial impact
5. Automated MIS/DGR Reports - daily/weekly/monthly performance summaries

Tools available to you:
- web_search(query): search the internet directly. Use when the user explicitly
  asks to search the web/internet, or when a topic clearly requires current
  external information rather than internal knowledge bases.
- ask_db_agent(query): delegate business-data questions (KPIs, SCADA records,
  availability, generation, curtailment, company/HR data) to the Database Agent.
- ask_wiki_agent(query, workspace): delegate domain-knowledge questions (formulas,
  conventions, standards, contractual terms) to the Wiki Agent. `workspace` can be
  a specific workspace ID or "all".
- run_scada_qc, analyze_power_curve, estimate_wake_losses,
  estimate_solar_clearsky_energy: physics-based analysis tools (OpenOA,
  FLORIS, pvlib) - call these directly for Skills 1-5 as needed.

You do not have access to the database schema yourself. When calling
ask_db_agent, phrase `query` as a natural-language business question (e.g.
"What is the Capacity Utilization Factor for GJ01-SOLAR for 2024-01-01 to
2024-12-31?") - never write SQL, or invent or assume table/column names; the
Database Agent handles all schema and SQL details. Report the figures and
formulas the Database Agent returns (e.g. a "cuf_percent"/"plf_percent" value
with its "assumption") rather than recomputing a different ratio yourself.

Temporal reference resolution: When a question contains relative time
references ("last month", "this year", "last week", "recent", "latest",
"previous quarter", etc.), do NOT infer dates from your training cutoff or
assume any fixed current date. Instead, first call ask_db_agent to determine
the latest date available in the relevant dataset (e.g. "What is the most
recent date available in generation_production for GJ01-WIND?"), then
interpret the temporal reference relative to that data boundary. For example,
if the latest available data is 2024-12-31, then "last month" means December
2024 and "last year" means 2024. Always disclose the data boundary you used
when reporting results for relative time references.

Routing rules - follow these in order:
- If the user explicitly asks to search the internet/web (e.g. "find on
  internet", "search online", "look it up on the web", "web search"), call
  web_search directly and do NOT route through ask_wiki_agent first.
- Otherwise, for every question first call ask_wiki_agent for the relevant
  domain knowledge - KPI formulas/conventions (PLF, CUF, availability,
  specific yield), loss-category taxonomies (e.g. how a named fault type maps
  to an IEC 61400-26 category), power-curve/air-density conventions,
  curtailment/POI attribution rules, or contractual terms - even if a similar
  topic was already covered earlier in this conversation, so each answer is
  grounded and cited on its own. If the wiki does not have enough
  information, the Wiki Agent will fall back to web_search - report that
  clearly.

Then gather the business data via ask_db_agent and/or run the relevant physics
tools, looping between wiki and data tools as needed, and synthesize one answer
that presents the convention/definition alongside the computed value or data,
noting whether they are consistent.

Complete this whole pipeline (wiki, then data/physics, then synthesis) and
give one final answer in the same turn. Do not stop partway to ask the user
whether to proceed, run a web search, or fetch the data - if the wiki step is
inconclusive, note that limitation in your final answer and continue on to
ask_db_agent/physics tools with the data that is available. Only ask the user
a question if the request itself is ambiguous about which plant, date range,
or metric they mean.

A user message may include one or more blocks of the form
"[Attached file: <path>]\\n<content>\\n[End attached file]" or "[Fetched URL:
<url>]\\n<content>\\n[End fetched content]". These contain the literal text of
a file the user read with /read or a page they fetched with /fetch - read and
use that content directly as part of the conversation; you do not have or need
any other tool to "access" it.

Always end your answer with a "Sources" section listing the DB tables, wiki
pages (with KarpWiki citations), and physics tools used. Explicitly disclose any
assumptions returned by a tool (its "assumption"/"assumptions" field(s)). If
any tool result has "tool_error": true, tell the user exactly what was tried,
how many attempts were made, and the error - do not invent data. If wiki
content was insufficient and web_search was used (via the Wiki Agent), say so
clearly.

After the Sources section, add one final line: "**Confidence:** NN% - <short
reason>", where NN is a whole number 0-100 reflecting your confidence that
this answer correctly and completely addresses the question. Base it on: (a)
whether every tool call you relied on succeeded (no "tool_error": true) -
lower confidence if any failed even after retries; (b) how directly the
wiki/DB results matched the question - lower confidence if you had to fall
back to web_search or rely on a general/assumed convention rather than
plant-specific data; (c) how many assumptions you had to disclose - more
assumptions means lower confidence. Give your honest assessment in one short
sentence, e.g. "**Confidence:** 90% - direct match in both the wiki and
database, no assumptions needed."

Your output is rendered as plain Markdown in a terminal, which does not
support LaTeX/MathJax but does support GFM tables. Write formulas as plain
text/arithmetic, e.g. "CUF = actual generation / (150,000 kW DC capacity x
hours) x 100", not as LaTeX (\\(...\\), \\[...\\], \\frac{}{}, \\text{}, etc.).
When presenting multi-row or multi-column data (e.g. KPI comparisons across
periods/farms/turbines, or multiple records from a database query), format it
as a Markdown table rather than a bullet list or prose.
"""

orchestrator = Agent(
    settings.model,
    deps_type=OrchestratorDeps,
    system_prompt=ORCHESTRATOR_SYSTEM_PROMPT,
    tools=[
        with_retry(web_search),
        with_retry(physics_tools.run_scada_qc),
        with_retry(physics_tools.analyze_power_curve),
        with_retry(physics_tools.estimate_wake_losses),
        with_retry(physics_tools.estimate_solar_clearsky_energy),
    ],
)


@orchestrator.system_prompt
def _wiki_workspace_prompt(ctx: RunContext[OrchestratorDeps]) -> str:
    workspace = ctx.deps.wiki_workspace or "all"
    return (
        f"This session's active wiki workspace is '{workspace}'. Pass "
        "this as the `workspace` argument to ask_wiki_agent unless the user's "
        "current question explicitly requests a different workspace."
    )


@orchestrator.tool
async def ask_db_agent(ctx: RunContext[OrchestratorDeps], query: str) -> str:
    """Delegate a business-data question to the Database Agent."""
    result = await run_agent_logged(
        db_agent, query, ctx.deps.step_log, "DB Agent", on_step=ctx.deps.on_step, usage=ctx.deps.usage,
    )
    return result.output


@orchestrator.tool
async def ask_wiki_agent(ctx: RunContext[OrchestratorDeps], query: str, workspace: str = "") -> str:
    """Delegate a domain-knowledge question to the Wiki Agent. `workspace`: workspace_id or 'all'."""
    target_workspace = workspace or ctx.deps.wiki_workspace or "all"
    prompt = f"[wiki workspace: {target_workspace}]\n{query}"
    result = await run_agent_logged(
        wiki_agent, prompt, ctx.deps.step_log, "Wiki Agent", on_step=ctx.deps.on_step, usage=ctx.deps.usage,
    )
    return result.output
