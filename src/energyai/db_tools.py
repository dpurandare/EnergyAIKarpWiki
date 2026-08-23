"""DuckDB-backed tools for data/company.db and data/kagent_sample.db.

Reuses reference/tool_generator.py's DuckDB-ATTACH-on-SQLite pattern for schema
introspection, but (per plan.md decision #3) does not generate per-table
get_all_X / get_X_by_id functions - a general read-only query tool and a small
set of canned KPI helpers cover those needs instead.
"""

from __future__ import annotations

import re
from pathlib import Path

import duckdb

from energyai.config import settings

_DATABASES: dict[str, Path] = {
    "company": settings.company_db,
    "kagent_sample": settings.kagent_db,
}

# A5/A6 assumptions (docs/FiveSkills.md) - not present in the DB schema, used
# by the KPI helpers below and disclosed in their results since exact PLF/CUF
# formulas are not formally frozen for this project.
GJ01_WIND_CAPACITY_KW = 200_000  # GJ01-WIND nameplate AC capacity (A5)
GJ01_SOLAR_DC_CAPACITY_KW = 150_000  # GJ01-SOLAR DC capacity, used for CUF (A6)


def _connect_and_attach(db_path: Path, alias: str) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    con.execute("INSTALL sqlite")
    con.execute("LOAD sqlite")
    escaped = str(db_path.resolve()).replace("'", "''")
    con.execute(f"ATTACH '{escaped}' AS \"{alias}\" (TYPE SQLITE, READ_ONLY)")
    con.execute(f'USE "{alias}"')
    return con


def _resolve_db(database: str) -> tuple[Path, str]:
    try:
        return _DATABASES[database], database
    except KeyError:
        raise ValueError(
            f"Unknown database '{database}'. Choose one of: {sorted(_DATABASES)}"
        ) from None


def _query(db_path: Path, alias: str, sql: str, params: tuple = ()) -> list[dict]:
    con = _connect_and_attach(db_path, alias)
    try:
        rows = con.execute(sql, params).fetchall()
        cols = [c[0] for c in con.description]
        return [dict(zip(cols, row)) for row in rows]
    finally:
        con.close()


def query_kagent_db(sql: str, params: tuple = ()) -> list[dict]:
    """Read-only query helper against kagent_sample.db, reused by physics_tools.py."""
    return _query(settings.kagent_db, "kagent_sample", sql, params)


# --- Metadata tool -----------------------------------------------------------


def get_database_metadata(database: str) -> dict:
    """Describe a database's tables and columns. Call this before run_sql_query.

    `database` is "company" (generic HR/projects demo) or "kagent_sample"
    (wind/solar turbine performance, availability, generation, and wind
    resource tables).
    """
    db_path, alias = _resolve_db(database)
    con = _connect_and_attach(db_path, alias)
    try:
        tables = [
            row[0]
            for row in con.execute(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_catalog = ? AND table_schema = 'main' ORDER BY table_name",
                [alias],
            ).fetchall()
        ]
        schema = {}
        for table in tables:
            cols = con.execute(
                "SELECT column_name, data_type FROM information_schema.columns "
                "WHERE table_catalog = ? AND table_schema = 'main' AND table_name = ? "
                "ORDER BY ordinal_position",
                [alias, table],
            ).fetchall()
            schema[table] = [{"column": c, "type": t} for c, t in cols]
    finally:
        con.close()
    return {"database": alias, "path": str(db_path), "tables": schema}


# --- Read-only query/aggregation tool -----------------------------------------

_ALLOWED_START = re.compile(r"^\s*(WITH|SELECT)\b", re.IGNORECASE)
_FORBIDDEN = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|ATTACH|DETACH|PRAGMA|COPY|EXPORT|IMPORT|VACUUM)\b",
    re.IGNORECASE,
)


def run_sql_query(database: str, sql: str, limit: int = 1000) -> list[dict]:
    """Run a read-only SQL query (SELECT/WITH only) against `database`.

    Call get_database_metadata(database) first to find table/column names.
    Results are capped at `limit` rows (default 1000).
    """
    if not _ALLOWED_START.match(sql):
        raise ValueError("Only SELECT/WITH queries are allowed.")
    if _FORBIDDEN.search(sql):
        raise ValueError("Query contains a forbidden keyword.")

    db_path, alias = _resolve_db(database)
    con = _connect_and_attach(db_path, alias)
    try:
        rows = con.execute(sql).fetchmany(limit)
        cols = [c[0] for c in con.description]
        return [dict(zip(cols, row)) for row in rows]
    finally:
        con.close()


# --- KPI helpers (Skill 1/3/4) -------------------------------------------------


def plant_load_factor(start_date: str, end_date: str) -> dict:
    """PLF (%) for GJ01-WIND over [start_date, end_date] (inclusive, "YYYY-MM-DD")."""
    rows = query_kagent_db(
        "SELECT SUM(actual_generation_kwh) AS actual_kwh, COUNT(*) AS days "
        "FROM generation_production WHERE farm_id = 'GJ01-WIND' AND date BETWEEN ? AND ?",
        (start_date, end_date),
    )
    actual_kwh = rows[0]["actual_kwh"] or 0.0
    hours = (rows[0]["days"] or 0) * 24
    plf = (actual_kwh / (GJ01_WIND_CAPACITY_KW * hours) * 100) if hours else 0.0
    return {
        "metric": "PLF",
        "farm_id": "GJ01-WIND",
        "period": {"start": start_date, "end": end_date},
        "actual_generation_kwh": actual_kwh,
        "capacity_kw": GJ01_WIND_CAPACITY_KW,
        "hours_in_period": hours,
        "plf_percent": round(plf, 2),
        "assumption": (
            "PLF = actual generation / (200,000 kW nameplate AC capacity x hours), "
            "the CERC PLF convention (docs/FiveSkills.md A5/A6). Exact formula is "
            "not formally frozen for this project."
        ),
    }


def capacity_utilization_factor(start_date: str, end_date: str) -> dict:
    """CUF (%) for GJ01-SOLAR over [start_date, end_date] (inclusive, "YYYY-MM-DD")."""
    rows = query_kagent_db(
        "SELECT SUM(actual_generation_kwh) AS actual_kwh, COUNT(*) AS days "
        "FROM generation_production WHERE farm_id = 'GJ01-SOLAR' AND date BETWEEN ? AND ?",
        (start_date, end_date),
    )
    actual_kwh = rows[0]["actual_kwh"] or 0.0
    hours = (rows[0]["days"] or 0) * 24
    cuf = (actual_kwh / (GJ01_SOLAR_DC_CAPACITY_KW * hours) * 100) if hours else 0.0
    return {
        "metric": "CUF",
        "farm_id": "GJ01-SOLAR",
        "period": {"start": start_date, "end": end_date},
        "actual_generation_kwh": actual_kwh,
        "capacity_kw_dc": GJ01_SOLAR_DC_CAPACITY_KW,
        "hours_in_period": hours,
        "cuf_percent": round(cuf, 2),
        "assumption": (
            "CUF = actual generation / (150,000 kW DC capacity x hours), the CERC "
            "convention used for the solar AEP target (docs/FiveSkills.md A6, which "
            "uses DC capacity for solar). Exact formula is not formally frozen for "
            "this project."
        ),
    }


def availability_percentage(start_date: str, end_date: str, turbine_id: str | None = None) -> dict:
    """Time-based turbine availability (%) over [start_date, end_date]."""
    where = "WHERE timestamp BETWEEN ? AND ?"
    params: list = [f"{start_date} 00:00:00", f"{end_date} 23:59:59"]
    if turbine_id:
        where += " AND turbine_id = ?"
        params.append(turbine_id)
    rows = query_kagent_db(
        f"SELECT AVG(is_available) AS avail_frac, COUNT(*) AS records, "
        f"SUM(downtime_minutes) AS downtime_minutes FROM availability_status {where}",
        tuple(params),
    )
    row = rows[0]
    avail_frac = row["avail_frac"] or 0.0
    return {
        "metric": "availability",
        "turbine_id": turbine_id or "all (GJ01-WIND fleet)",
        "period": {"start": start_date, "end": end_date},
        "records": row["records"],
        "downtime_minutes": row["downtime_minutes"] or 0.0,
        "availability_percent": round(avail_frac * 100, 2),
        "assumption": (
            "Time-based availability per IEC 61400-26-2 = average of "
            "availability_status.is_available across 10-minute records (each "
            "record assumed to represent an equal time interval)."
        ),
    }


def downtime_by_category(start_date: str, end_date: str, turbine_id: str | None = None) -> dict:
    """Downtime minutes and lost energy grouped by IEC 61400-26 loss_category."""
    where = "WHERE timestamp BETWEEN ? AND ? AND loss_category IS NOT NULL"
    params: list = [f"{start_date} 00:00:00", f"{end_date} 23:59:59"]
    if turbine_id:
        where += " AND turbine_id = ?"
        params.append(turbine_id)
    categories = query_kagent_db(
        f"SELECT loss_category, SUM(downtime_minutes) AS downtime_minutes, "
        f"SUM(lost_energy_kwh) AS lost_energy_kwh, COUNT(*) AS events "
        f"FROM availability_status {where} "
        f"GROUP BY loss_category ORDER BY lost_energy_kwh DESC",
        tuple(params),
    )
    return {
        "metric": "downtime_by_category",
        "turbine_id": turbine_id or "all (GJ01-WIND fleet)",
        "period": {"start": start_date, "end": end_date},
        "categories": categories,
        "assumption": (
            "Categories follow availability_status.loss_category, an IEC 61400-26 "
            "loss-taxonomy mapping (docs/FiveSkills.md A3/A8, DNV white paper)."
        ),
    }


def curtailment_totals(start_date: str, end_date: str) -> dict:
    """Curtailed energy (kWh) by farm/technology over [start_date, end_date]."""
    by_farm = query_kagent_db(
        "SELECT farm_id, technology, SUM(curtailment_kwh) AS curtailment_kwh, "
        "COUNT(*) FILTER (WHERE curtailment_kwh > 0) AS curtailment_days "
        "FROM generation_production WHERE date BETWEEN ? AND ? "
        "GROUP BY farm_id, technology",
        (start_date, end_date),
    )
    return {
        "metric": "curtailment_totals",
        "period": {"start": start_date, "end": end_date},
        "by_farm": by_farm,
        "assumption": (
            "Curtailment = generation_production.curtailment_kwh, pre-derived in "
            "the sample data (docs/FiveSkills.md A7: grid curtailment affects wind "
            "only; POI-limit curtailment is split proportionally between wind and "
            "solar)."
        ),
    }
