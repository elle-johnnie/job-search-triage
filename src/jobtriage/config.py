"""Settings from environment variables, with an optional local .env file."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _load_dotenv(path: Path = Path(".env")) -> None:
    """Minimal .env loader so we don't need another dependency. Real env vars win."""
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip())


@dataclass(frozen=True)
class Settings:
    db_path: Path
    model: str
    profile_path: Path


def load_settings() -> Settings:
    _load_dotenv()
    return Settings(
        db_path=Path(os.environ.get("JOBTRIAGE_DB", "data/jobtriage.db")),
        model=os.environ.get("JOBTRIAGE_MODEL", "claude-haiku-5-5"),
        profile_path=Path(os.environ.get("JOBTRIAGE_PROFILE", "fit_profile.yaml")),
    )
