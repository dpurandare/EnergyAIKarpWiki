"""Application configuration loaded from environment variables / .env."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _bool_env(name: str, default: str) -> bool:
    return os.environ.get(name, default).strip().lower() in ("1", "true", "yes", "on")


@dataclass
class Settings:
    # LLM
    openai_api_key: str = field(default_factory=lambda: os.environ.get("OPENAI_API_KEY", ""))
    model: str = field(default_factory=lambda: os.environ.get("OPENAI_MODEL", "openai-chat:gpt-4o"))

    # Fault tolerance / progress reporting
    max_retries: int = field(default_factory=lambda: int(os.environ.get("MAX_RETRIES", "3")))
    show_progress: bool = field(default_factory=lambda: _bool_env("SHOW_PROGRESS", "true"))

    # Databases
    company_db: Path = field(default_factory=lambda: PROJECT_ROOT / "data" / "company.db")
    kagent_db: Path = field(default_factory=lambda: PROJECT_ROOT / "data" / "kagent_sample.db")

    # KarpWiki MCP server settings
    karpwiki_python: str = field(default_factory=lambda: os.environ.get("KARPWIKI_PYTHON", sys.executable))
    karpwiki_database_url: str = field(
        default_factory=lambda: os.environ.get(
            "KARPWIKI_DATABASE_URL", "postgresql+asyncpg://karpwiki:karpwiki@localhost:5432/karpwiki"
        )
    )
    karpwiki_celery_broker_url: str = field(
        default_factory=lambda: os.environ.get("KARPWIKI_CELERY_BROKER_URL", "redis://localhost:6379/0")
    )
    karpwiki_object_store_url: str = field(
        default_factory=lambda: os.environ.get(
            "KARPWIKI_OBJECT_STORE_URL", f"file://{PROJECT_ROOT / 'var' / 'objectstore'}"
        )
    )
    karpwiki_mcp_user: str = field(default_factory=lambda: os.environ.get("KARPWIKI_MCP_USER", "admin"))
    karpwiki_mcp_groups: str = field(default_factory=lambda: os.environ.get("KARPWIKI_MCP_GROUPS", "admin"))
    karpwiki_default_workspace: str = field(
        default_factory=lambda: os.environ.get("KARPWIKI_DEFAULT_WORKSPACE", "")
    )


settings = Settings()
