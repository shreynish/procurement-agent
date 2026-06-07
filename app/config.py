"""
Configuration module — loads fixtures and provides app-wide settings.

All environment-driven settings are defined here as module-level constants.
Values are read from environment variables first, falling back to defaults.
A ``.env`` file in the project root is loaded automatically for local development.

Usage in other modules::

    from app.config import PLANNER_MODE, OPENAI_API_KEY
"""

import json
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

# ─── Load .env file (for local development) ─────────────────────────────────────

BASE_DIR = Path(__file__).resolve().parent.parent
FIXTURES_DIR = BASE_DIR / "fixtures"

load_dotenv(BASE_DIR / ".env")  # no-op if .env doesn't exist

# ─── Settings ───────────────────────────────────────────────────────────────────
# All settings read from env vars with sensible defaults.
# Override via .env file or system environment variables.

# Planner: "rule_based" (default) or "llm"
PLANNER_MODE: str = os.environ.get("PLANNER_MODE", "rule_based")

# LLM settings (only needed when PLANNER_MODE="llm")
OPENAI_API_KEY: str = os.environ.get("OPENAI_API_KEY", "")
OPENAI_MODEL: str = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")

# Logging
LOG_LEVEL: str = os.environ.get("LOG_LEVEL", "INFO")


# ─── Fixture Loaders ────────────────────────────────────────────────────────────

def _load_json(filename: str) -> Any:
    """Load a JSON fixture file from the fixtures directory."""
    filepath = FIXTURES_DIR / filename
    with open(filepath, "r", encoding="utf-8") as f:
        return json.load(f)


def load_catalog() -> list[dict]:
    """Return the product catalog list."""
    return _load_json("catalog.json")


def load_policies() -> dict:
    """Return company procurement policies."""
    return _load_json("policies.json")


def load_budgets() -> dict:
    """Return department budget allocations."""
    return _load_json("budgets.json")


def load_sample_requests() -> list[dict]:
    """Return the sample request scenarios for testing."""
    return _load_json("sample_requests.json")
