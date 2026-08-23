import asyncio
from datetime import date
from karpwiki import models, versioning, search
from karpwiki.db import session_scope

PAGES = [
    {
        "path": "concepts/iec-61400-26.md",
        "page_type": models.PageType.concept,
        "title": "IEC 61400-26 Availability and Loss Taxonomy",
        "description": "Standard definitions for wind turbine availability and downtime loss attribution categories",
        "tags": ["standard", "availability", "iec", "losses", "downtime"],
        "body": """# IEC 61400-26 Availability and Loss Categorization

IEC 61400-26 defines information models and categorical breakdowns for wind turbine availability and energy loss attribution.

## Loss Categories
1. **Grid**: Downtime or power limitation due to grid unavailability, grid frequency/voltage excursions, or utility-instructed curtailment.
2. **Scheduled**: Planned maintenance, statutory inspections, periodic servicing.
3. **Technical**: Unplanned component failures (e.g. gearbox fault, generator fault, pitch system error, converter trip), corrective maintenance.
4. **Environmental**: High wind cut-out, low wind standby, icing, extreme temperature, lightning, external environmental factors.

## Formulas
- **Time-based Availability**: Available hours / Total period hours * 100% (IEC 61400-26-2)
- **Energy-based Availability**: Actual Generation / (Actual Generation + Lost Energy) * 100%
"""
    },
    {
        "path": "concepts/cerc-kpis.md",
        "page_type": models.PageType.concept,
        "title": "CERC and Indian Regulatory KPI Conventions",
        "description": "Plant Load Factor (PLF) and Capacity Utilization Factor (CUF) definitions under CERC regulations",
        "tags": ["cerc", "plf", "cuf", "kpi", "regulatory", "india"],
        "body": """# Indian Regulatory & CERC KPI Conventions

## Plant Load Factor (PLF) for Wind Plants
- **Formula**: PLF (%) = (Total Actual Generation in kWh) / (Nameplate AC Capacity in kW * Total Period Hours) * 100
- For GJ01-WIND, the nameplate AC capacity is 200,000 kW (200 MW).

## Capacity Utilization Factor (CUF) for Solar Plants
- **Formula**: CUF (%) = (Total Actual Generation in kWh) / (Total DC Capacity in kW * Total Period Hours) * 100
- For GJ01-SOLAR, the total DC capacity is 150,000 kW (150 MW DC / 130 MW AC). CERC tariffs specify evaluation against DC installed capacity.

## Annual Energy Production (AEP) Targets
- Standard base year hours: 8,760 hours (or 8,784 hours in a leap year).
"""
    },
    {
        "path": "entities/gj01-hybrid-plant.md",
        "page_type": models.PageType.entity,
        "title": "GJ01 Hybrid Wind-Solar Plant Specification",
        "description": "Technical specifications, capacities, POI limits, and configuration for GJ01 hybrid plant",
        "tags": ["gj01", "hybrid", "wind", "solar", "specs", "poi"],
        "body": """# GJ01 Hybrid Wind + Solar Plant Specs

- **Location**: Gujarat, India (Surajbari / Rajkot corridor)
- **Wind Farm**: GJ01-WIND, 200 MW nameplate AC capacity (80 x 2.5 MW turbines, rotor diameter 132m, hub height 90m)
- **Solar Farm**: GJ01-SOLAR, 150 MW DC capacity / 130 MW AC inverter capacity (PR 0.82)
- **Shared POI (Point of Interconnection)**: Export limit 250 MW AC. When combined simultaneous wind and solar generation exceeds 250 MW, hybrid curtailment occurs.
"""
    }
]

async def seed_page(p):
    page_id = None
    async with session_scope() as session:
        existing = await session.execute(
            models.WikiPage.__table__.select().where(
                models.WikiPage.workspace_id == 'energy',
                models.WikiPage.path == p['path']
            )
        )
        if not existing.first():
            page = await versioning.create_page(
                session,
                workspace_id='energy',
                path=p['path'],
                page_type=p['page_type'],
                title=p['title'],
                description=p['description'],
                date=date.today(),
                tags=p['tags'],
                body=p['body'],
                author='user:admin',
                status=models.PageStatus.published,
                change_summary='Initial domain knowledge seed'
            )
            page_id = page.page_id
            print(f"Created: {p['title']}")
        else:
            print(f"Page exists: {p['path']}")
    
    if page_id:
        async with session_scope() as index_sess:
            await search.reindex(index_sess, page_id=page_id)
        print(f"Indexed: {p['title']}")

async def main():
    for p in PAGES:
        await seed_page(p)

if __name__ == "__main__":
    asyncio.run(main())
