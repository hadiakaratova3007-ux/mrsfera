"""Настройки приложения. Читаются из файла .env (см. .env.example)."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

DATA_DIR = ROOT / "data"
SAMPLES_DIR = DATA_DIR / "samples"
DB_PATH = Path(os.getenv("MRS_DB_PATH", DATA_DIR / "mrsfera.db"))

GIGACHAT_AUTH_KEY = os.getenv("GIGACHAT_AUTH_KEY", "").strip()
GIGACHAT_SCOPE = os.getenv("GIGACHAT_SCOPE", "GIGACHAT_API_PERS")
GIGACHAT_VISION_MODEL = os.getenv("GIGACHAT_VISION_MODEL", "GigaChat-2-Max")
GIGACHAT_TEXT_MODEL = os.getenv("GIGACHAT_TEXT_MODEL", "GigaChat-2")
GIGACHAT_CA_BUNDLE = os.getenv("GIGACHAT_CA_BUNDLE", "").strip()
GIGACHAT_VERIFY_SSL = os.getenv("GIGACHAT_VERIFY_SSL", "true").lower() in ("1", "true", "yes")

LLM_LIMIT_PER_SESSION = int(os.getenv("LLM_LIMIT_PER_SESSION", "20"))
LLM_LIMIT_WINDOW_HOURS = int(os.getenv("LLM_LIMIT_WINDOW_HOURS", "24"))

APP_BASE_URL = os.getenv("APP_BASE_URL", "http://localhost:8501").rstrip("/")


def llm_mode() -> str:
    """'gigachat' если задан ключ, иначе 'demo' (без внешней LLM)."""
    return "gigachat" if GIGACHAT_AUTH_KEY else "demo"
