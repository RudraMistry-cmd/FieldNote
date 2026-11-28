"""Safe local storage configuration without exposing filesystem details in API errors."""

from __future__ import annotations

import os
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DATABASE_PATH = _PROJECT_ROOT / ".research-jobs.sqlite3"
LEGACY_JOBS_PATH = _PROJECT_ROOT / ".research-jobs.json"


def _dotenv_value(name: str) -> str | None:
    env_file = _PROJECT_ROOT / ".env"
    try:
        lines = env_file.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        if key.strip() != name:
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
            value = value[1:-1]
        return value or None
    return None


def database_path() -> Path:
    """Return the configured SQLite path, defaulting to an ignored local file."""

    configured = os.environ.get("WRA_RESEARCH_DATABASE_PATH") or _dotenv_value("WRA_RESEARCH_DATABASE_PATH")
    return Path(configured).expanduser() if configured else DEFAULT_DATABASE_PATH
