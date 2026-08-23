# Energy AI (KarpWiki Edition)

A multi-agent CLI assistant for the GJ01 hybrid wind+solar plant (GJ01-WIND 200 MW / GJ01-SOLAR 150 MW DC, 130 MW AC), covering the "Five Skills" described in `docs/FiveSkills.md`:

1. **SCADA QC + KPI Engine** (PLF, CUF, availability, downtime, specific yield)
2. **Power Curve Deviation Analysis** (turbines vs. reference power curve)
3. **Availability + Loss Attribution** (IEC 61400-26 categories)
4. **Curtailment Quantification + Hybrid POI** (grid/POI curtailment, financial impact)
5. **Automated MIS/DGR report generation** (daily/weekly/monthly summaries)

This application integrates Andrej Karpathy's LLM Wiki pattern via **KarpWiki** (`src/karpwiki/`) as the unified enterprise wiki knowledge base.

---

## Architecture Overview

- **Orchestrator (`src/energyai/agents.py`)**: Plans approach, coordinates tools, delegates domain-knowledge queries to Wiki Agent and plant data queries to DB Agent, runs physics tools, and synthesizes responses with GFM formatting, citations, disclosed assumptions, and confidence ratings.
- **Wiki Agent (`src/energyai/wiki_tools.py`, `src/energyai/agents.py`)**: Interfaces directly with KarpWiki via FastMCP / MCP stdio transport (`python -m karpwiki.mcp_server`). Searches full-text indexed documents (`wiki_search`), reads pages (`wiki_get_page`), browses workspace catalogs (`wiki_list_pages`), and ingests content (`wiki_submit`).
- **DB Agent (`src/energyai/db_tools.py`)**: Read-only DuckDB engine querying SQLite databases `data/company.db` and `data/kagent_sample.db` with canned KPI helpers (PLF, CUF, availability, downtime attribution, curtailment).
- **Physics Tools (`src/energyai/physics_tools.py`)**: Direct Orchestrator tools using OpenOA (SCADA QC, power curve deviation), FLORIS (wake loss simulation), and pvlib (solar clear-sky irradiance).
- **Retry & Fault Tolerance (`src/energyai/retry.py`)**: Automatic retries for transient tool failures.
- **Progress Tracking (`src/energyai/progress.py`)**: Live step-by-step collapsed logging inspectable via `/details [n]`.

---

## Prerequisites

- **Linux / macOS** (Python 3.11 or higher)
- **PostgreSQL 15+** (running locally or accessible over network for KarpWiki)
- **Redis 7+** (for background task broker)
- **OpenAI API Key**

---

## End-to-End Installation & Setup Guide

### 1. Clone & Navigate to Repository

```bash
cd /home/deepak/Lab/EnergyAIKarpWiki
```

### 2. Create and Activate Virtual Environment

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install Dependencies

Install all core dependencies and register `energyai` and `karpwiki` packages:

```bash
pip install --upgrade pip
pip install -r requirements.txt
pip install -e .
```

### 4. Configure Environment Variables

Copy the example environment file:

```bash
cp .env.example .env
```

Edit `.env` and configure your API key and connection strings:

```ini
# OpenAI (Required)
OPENAI_API_KEY=sk-...
OPENAI_MODEL=openai-chat:gpt-4o

# Fault Tolerance & Progress Reporting
MAX_RETRIES=3
SHOW_PROGRESS=true

# KarpWiki PostgreSQL & Redis Backend
KARPWIKI_DATABASE_URL=postgresql+asyncpg://karpwiki:karpwiki@localhost:5432/karpwiki
KARPWIKI_CELERY_BROKER_URL=redis://localhost:6379/0
KARPWIKI_OBJECT_STORE_URL=file://./var/objectstore
KARPWIKI_MCP_USER=admin
KARPWIKI_MCP_GROUPS=admin
KARPWIKI_DEFAULT_WORKSPACE=energy
```

### 5. Initialize PostgreSQL Database & Apply Migrations

Ensure PostgreSQL is running, create the `karpwiki` database/user if not already present, and apply Alembic migrations:

```bash
# Apply schema migrations to create all KarpWiki tables
alembic upgrade head
```

### 6. Seed Initial Workspace & Knowledge Base

Seed the `energy` workspace and default domain knowledge (IEC 61400-26 standards, CERC formulas, GJ01 plant specs):

```bash
python scripts/seed_wiki.py
```

### 7. Ingest Multi-Format Domain Documents

Ingest all documentation files (`.md`, `.pdf`, `.json`, `.csv`, `.sql`, `.ipynb`, `.yaml`, etc.) into KarpWiki:

```bash
python scripts/ingest_docs.py
```

---

## Running the Application

Launch the interactive CLI assistant using the startup script:

```bash
./run.sh
```

Or run directly via Python:

```bash
source .venv/bin/activate
python -m energyai.main
```

---

## Interactive Slash Commands

| Command | Description |
| --- | --- |
| `/help` | List all available slash commands |
| `/skills` | Display the Five Skills and example questions |
| `/progress on\|off` | Toggle live progress reporting (default: on) |
| `/details [n]` | Inspect arguments and results for step `n` of the last run |
| `/wiki [workspace_id\|all]` | Switch the active KarpWiki workspace filter |
| `/wiki list` | List available workspaces in KarpWiki |
| `/wiki upload <path> [workspace_id]` | Submit a local document to KarpWiki |
| `/read <path>` | Attach a local text file to the next prompt |
| `/fetch <url>` | Fetch web page text and attach to the next prompt |
| `/reset` | Clear conversation history and start fresh |
| `/retries <n>` | Modify the retry count for this session |
| `/exit`, `/quit` | Exit the application |

---

## Example Queries to Try

- **Skill 1 (SCADA QC & PLF)**:
  > *"What was the Plant Load Factor for GJ01 in March 2024? What CERC formula is used?"*
  > *"Run SCADA QC on turbine T001 for the first week of January 2024."*

- **Skill 2 (Power Curve Deviation)**:
  > *"Analyze turbine T001's power curve against the reference curve in 2024."*

- **Skill 3 (Availability & Loss Attribution)**:
  > *"Break down downtime by category for GJ01-WIND in 2024 according to IEC 61400-26."*

- **Skill 4 (Curtailment Quantification)**:
  > *"How much energy was curtailed at GJ01 in 2024, and what was the financial impact at the shared POI?"*

- **Skill 5 (Automated MIS/DGR Report)**:
  > *"Generate a daily generation report for GJ01 on 2024-06-15."*

---

## Validating Data & Physics Models

To verify all 6 SQLite database tables and 77 referential integrity and KPI checks:

```bash
python scripts2/validate_db.py
```
