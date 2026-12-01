"""Runtime configuration for MVP-1.

All limits can be overridden with environment variables where documented in
the development plan (section 8).  The API key is read from the environment
first, then from the local ``.deepseek_key`` file; it is never written to logs,
the database, the browser, or version snapshots.
"""

import os
from pathlib import Path
from typing import Optional


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("MVP_DATA_DIR", str(BASE_DIR / "data"))).resolve()
SAMPLES_DIR = Path(
    os.environ.get("MVP_SAMPLES_DIR", str(BASE_DIR / "data" / "samples"))
).resolve()
UPLOAD_DIR = DATA_DIR / "uploads"
DB_PATH = DATA_DIR / "app.db"
STATIC_DIR = BASE_DIR / "static"

VERSION = "0.1.0"

# Input rules (section 1.2 / 8 of the development plan).
MIN_PAPERS = 2
MAX_PAPERS = 100
MAX_FILE_MB = 50
MAX_FILE_BYTES = MAX_FILE_MB * 1024 * 1024

# Pipeline rules.
MAX_CONCURRENCY = 3
MAX_CHARS_PER_PAPER = 12000
RUN_TIMEOUT_SEC = 1800
PRICE_PER_1M_TOKENS = 1.0  # CNY; admin-configurable via env
SHORT_DRAFT_ENABLED = False  # RED-05 conditional; teacher confirmation required

# OCR fallback: local macOS Vision helper, no third-party upload.
OCR_ENABLED = os.environ.get("OCR_ENABLED", "true").strip().lower() in (
    "1",
    "true",
    "yes",
    "on",
)
OCR_BIN = BASE_DIR / "bin" / "ocr_pdf"
OCR_MAX_PAGES = 300
OCR_TIMEOUT_SEC = 300
OCR_MIN_TEXT_CHARS = 200

# LLM configuration.
def _secret(name: str, filename: str) -> str:
    """Environment wins; a local 0600 file is the fallback."""
    value = os.environ.get(name, "").strip()
    if value:
        return value
    path = BASE_DIR / filename
    try:
        if path.is_file():
            return path.read_text(encoding="utf-8").strip()
    except OSError:
        return ""
    return ""


LLM_PROVIDER = os.environ.get("LLM_PROVIDER", "mock").strip().lower()
DEEPSEEK_API_KEY = _secret("DEEPSEEK_API_KEY", ".deepseek_key")
DEEPSEEK_BASE_URL = os.environ.get(
    "DEEPSEEK_BASE_URL", "https://api.deepseek.com"
).strip().rstrip("/")
DEEPSEEK_MODEL = os.environ.get("DEEPSEEK_MODEL", "deepseek-chat").strip()

# Optional overrides used by the pipeline.  They are intentionally read at
# import time so a process has one stable set of limits.
def _int_env(name: str, default: int, minimum: int = 1) -> int:
    try:
        value = int(os.environ.get(name, str(default)))
    except (TypeError, ValueError):
        return default
    return value if value >= minimum else default


def _float_env(name: str, default: float, minimum: float = 0.0) -> float:
    try:
        value = float(os.environ.get(name, str(default)))
    except (TypeError, ValueError):
        return default
    return value if value >= minimum else default


MAX_CONCURRENCY = _int_env("MAX_CONCURRENCY", MAX_CONCURRENCY)
MIN_PAPERS = _int_env("MIN_PAPERS", MIN_PAPERS, 1)
MAX_PAPERS = _int_env("MAX_PAPERS", MAX_PAPERS)
MAX_FILE_MB = _int_env("MAX_FILE_MB", MAX_FILE_MB)
MAX_FILE_BYTES = MAX_FILE_MB * 1024 * 1024
MAX_CHARS_PER_PAPER = _int_env("MAX_CHARS_PER_PAPER", MAX_CHARS_PER_PAPER, 1000)
RUN_TIMEOUT_SEC = _int_env("RUN_TIMEOUT_SEC", RUN_TIMEOUT_SEC, 10)
PRICE_PER_1M_TOKENS = _float_env(
    "PRICE_PER_1M_TOKENS", PRICE_PER_1M_TOKENS, minimum=0.0
)
SHORT_DRAFT_ENABLED = os.environ.get(
    "SHORT_DRAFT_ENABLED", "false"
).strip().lower() in ("1", "true", "yes", "on")
OCR_MAX_PAGES = _int_env("OCR_MAX_PAGES", OCR_MAX_PAGES, 1)
OCR_TIMEOUT_SEC = _int_env("OCR_TIMEOUT_SEC", OCR_TIMEOUT_SEC, 10)
OCR_MIN_TEXT_CHARS = _int_env("OCR_MIN_TEXT_CHARS", OCR_MIN_TEXT_CHARS, 20)


def deepseek_configured() -> bool:
    return bool(DEEPSEEK_API_KEY)


def default_provider() -> str:
    if LLM_PROVIDER in ("mock", "deepseek"):
        if LLM_PROVIDER == "deepseek" and not deepseek_configured():
            return "mock"
        return LLM_PROVIDER
    return "mock"


def ensure_dirs() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
