"""Runtime configuration, read from environment variables (and server/.env)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

SERVER_DIR = Path(__file__).resolve().parent.parent
load_dotenv(SERVER_DIR / ".env")


@dataclass(frozen=True)
class Config:
    ai_provider: str
    ai_api_key: str
    ai_model: str
    ai_base_url: str
    ollama_url: str
    ollama_model: str
    ai_timeout: float
    ai_fallback: bool
    cache_ttl_hours: float
    extension_id: str
    dashboard_password: str
    db_path: Path
    demo_mode: bool
    rate_limit_per_min: int


def _flag(name: str, default: str = "0") -> bool:
    return os.environ.get(name, default).strip().lower() in ("1", "true", "yes", "on")


def load_config() -> Config:
    on_vercel = bool(os.environ.get("VERCEL"))
    # Serverless file systems are read-only except /tmp.
    db_path = Path(os.environ.get("DB_PATH", "/tmp/nestguard.db" if on_vercel else "nestguard.db"))
    if not db_path.is_absolute():
        db_path = SERVER_DIR / db_path
    return Config(
        ai_provider=os.environ.get("AI_PROVIDER", "groq").strip().lower(),
        ai_api_key=os.environ.get("AI_API_KEY", "").strip(),
        ai_model=os.environ.get("AI_MODEL", "openai/gpt-oss-20b"),
        ai_base_url=os.environ.get("AI_BASE_URL", "https://api.groq.com/openai/v1").rstrip("/"),
        ollama_url=os.environ.get("OLLAMA_URL", "http://localhost:11434").rstrip("/"),
        ollama_model=os.environ.get("OLLAMA_MODEL", "llama3"),
        ai_timeout=float(os.environ.get("AI_TIMEOUT", "15")),
        ai_fallback=os.environ.get("AI_FALLBACK", "keywords").strip().lower() != "off",
        cache_ttl_hours=float(os.environ.get("CACHE_TTL_HOURS", "24")),
        extension_id=os.environ.get("EXTENSION_ID", "").strip(),
        dashboard_password=os.environ.get("DASHBOARD_PASSWORD", ""),
        db_path=db_path,
        # Public demo: nothing is written to the activity log (no browsing history is stored).
        demo_mode=_flag("DEMO_MODE", "1" if on_vercel else "0"),
        rate_limit_per_min=int(os.environ.get("RATE_LIMIT_PER_MIN", "30")),
    )
