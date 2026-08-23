"""Comprehensive document ingestion script for all document types from /home/deepak/Lab/EnergyAIRAG/docs into KarpWiki."""

import asyncio
import json
import os
import re
from datetime import date
from pathlib import Path
from typing import Optional

from karpwiki import doc_extract, models, search, versioning
from karpwiki.db import session_scope

DOCS_DIR = Path("/home/deepak/Lab/EnergyAIRAG/docs")
WORKSPACE_ID = "energy"
AUTHOR = "user:admin"

IGNORE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".ico", ".gitignore", ".pyc"}


def extract_title(content: str, default: str) -> str:
    """Extract first # Heading 1 as title, or default."""
    for line in content.splitlines():
        line = line.strip()
        if line.startswith("# "):
            return line[2:].strip()
    return default


def extract_description(content: str, default: str) -> str:
    """Extract brief description from first non-heading paragraph."""
    for paragraph in content.split("\n\n"):
        p = paragraph.strip()
        if p and not p.startswith("#") and not p.startswith("---") and not p.startswith("```"):
            clean = " ".join(p.split())
            if len(clean) > 20:
                return clean[:200]
    return default


def parse_ipynb(payload: bytes) -> str:
    """Parse Jupyter Notebook into clean markdown representation."""
    try:
        nb = json.loads(payload.decode("utf-8", errors="replace"))
        cells_text = []
        cells = nb.get("cells", [])
        for cell in cells:
            cell_type = cell.get("cell_type")
            source = "".join(cell.get("source", []))
            if cell_type == "markdown":
                cells_text.append(source)
            elif cell_type == "code":
                cells_text.append(f"```python\n{source}\n```")
        return "\n\n".join(cells_text)
    except Exception:
        return payload.decode("utf-8", errors="replace")


def get_file_content(file_path: Path) -> Optional[str]:
    """Read and extract text from any supported file type."""
    ext = file_path.suffix.lower()
    if ext in IGNORE_EXTENSIONS:
        return None

    raw_bytes = file_path.read_bytes()
    if not raw_bytes:
        return None

    if ext == ".ipynb":
        return parse_ipynb(raw_bytes)
    
    extracted = doc_extract.extract_text(file_path.name, raw_bytes)
    if extracted and extracted.strip():
        # Wrap structured text if not markdown
        if ext in (".json", ".sql", ".yaml", ".yml", ".py", ".ts", ".js", ".css"):
            lang = ext.lstrip(".")
            return f"# {file_path.name}\n\n```{lang}\n{extracted}\n```"
        return extracted
    return None


def generate_tags(rel_path: Path) -> list[str]:
    """Generate meaningful tags based on path, extension and filename."""
    tags = set(["energy", "documentation"])
    ext = rel_path.suffix.lower().lstrip(".")
    if ext:
        tags.add(ext)

    for part in rel_path.parts:
        part_clean = re.sub(r"[^\w]", " ", part.lower()).split()
        for word in part_clean:
            if len(word) > 3 and word not in ("digital", "master", "data", "standard", "docs", "file"):
                tags.add(word)

    name = rel_path.stem.lower()
    if "dnv" in name:
        tags.update(["dnv", "availability", "kpi", "standard"])
    if "loss" in name or "taxonomy" in name:
        tags.update(["losses", "waterfall", "attribution", "downtime"])
    if "ppa" in name or "seci" in name:
        tags.update(["ppa", "seci", "contract", "tariff", "wind"])
    if "iea" in name or "task43" in name or "wra" in name:
        tags.update(["iea", "task43", "wra", "wind", "resource"])
    if "calibration" in name or "anemometer" in name:
        tags.update(["calibration", "anemometer", "sensor", "qc"])
    return sorted(list(tags))[:10]


async def ingest_file(file_path: Path):
    text = get_file_content(file_path)
    if not text or not text.strip():
        return False

    rel_path = file_path.relative_to(DOCS_DIR)
    path_str = str(rel_path)
    title = extract_title(text, rel_path.stem.replace("_", " ").replace("-", " ").title())
    description = extract_description(text, f"Documentation page for {title}")
    tags = generate_tags(rel_path)

    # Determine page type
    page_type = models.PageType.source
    if any(k in path_str.lower() for k in ("definition", "taxonomy", "concept", "standard")):
        page_type = models.PageType.concept
    elif any(k in path_str.lower() for k in ("ppa", "plant", "certificate", "schema")):
        page_type = models.PageType.entity

    page_id = None
    async with session_scope() as session:
        existing = await session.execute(
            models.WikiPage.__table__.select().where(
                models.WikiPage.workspace_id == WORKSPACE_ID,
                models.WikiPage.path == path_str,
            )
        )
        row = existing.first()
        if not row:
            page = await versioning.create_page(
                session,
                workspace_id=WORKSPACE_ID,
                path=path_str,
                page_type=page_type,
                title=title,
                description=description,
                date=date.today(),
                tags=tags,
                body=text,
                author=AUTHOR,
                status=models.PageStatus.published,
                change_summary=f"Ingested from {file_path.name}",
            )
            page_id = page.page_id
            print(f"Created: {path_str} -> '{title}' ({file_path.suffix})")
        else:
            print(f"Already exists: {path_str}")

    if page_id:
        async with session_scope() as index_sess:
            await search.reindex(index_sess, page_id=page_id)
        print(f"Indexed: {title}")
    return True


async def main():
    print(f"Starting ingestion from {DOCS_DIR} into KarpWiki workspace '{WORKSPACE_ID}'...")
    all_files = sorted(list(DOCS_DIR.rglob("*")))
    files = [f for f in all_files if f.is_file() and f.suffix.lower() not in IGNORE_EXTENSIONS]
    print(f"Found {len(files)} ingestible documents of various types.")

    success_count = 0
    for f in files:
        try:
            if await ingest_file(f):
                success_count += 1
        except Exception as e:
            print(f"Error ingesting {f}: {e}")

    print(f"\nIngestion finished! Successfully processed {success_count} documents into KarpWiki.")


if __name__ == "__main__":
    asyncio.run(main())
