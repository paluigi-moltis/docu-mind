"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# ── Paths ──────────────────────────────────────────────────────────────────
BASE_DIR: Path = Path(__file__).resolve().parent.parent.parent
SCHEMAS_DIR: Path = BASE_DIR / "schemas"
UPLOADS_DIR: Path = BASE_DIR / "uploads"
DATA_DIR: Path = BASE_DIR / "data"
LANCEDB_DIR: Path = DATA_DIR / "lancedb"

# Ensure directories exist
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
LANCEDB_DIR.mkdir(parents=True, exist_ok=True)

# ── LLM (OpenAI-compatible) ───────────────────────────────────────────────
LLM_API_BASE_URL: str = os.getenv("LLM_API_BASE_URL", "https://api.openai.com/v1")
LLM_API_KEY: str = os.getenv("LLM_API_KEY", "")
LLM_MODEL: str = os.getenv("LLM_MODEL", "gpt-4o-mini")

# ── RSS ────────────────────────────────────────────────────────────────────
RSS_POLL_INTERVAL: int = int(os.getenv("RSS_POLL_INTERVAL", "1800"))
