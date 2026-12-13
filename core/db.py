"""Хранилище SQLite: сессии, версии ведомости, журнал запросов к LLM (лимиты),
экспорты и песочница «ЭИОС вуза» (с поддержкой оценок по датам)."""
import json
import secrets
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta

from core import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL,
    share_token TEXT UNIQUE NOT NULL
);
CREATE TABLE IF NOT EXISTS versions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL REFERENCES sessions(id),
    version_no INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    source TEXT NOT NULL,          -- recognition | edit | rollback
    comment TEXT,
    payload TEXT NOT NULL          -- JSON: таблица, флаги, настройки, сводка
);
CREATE TABLE IF NOT EXISTS llm_calls (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    ts TEXT NOT NULL,
    kind TEXT NOT NULL,            -- vision | text
    model TEXT,
    ok INTEGER NOT NULL,
    latency_ms INTEGER,
    note TEXT
);
CREATE TABLE IF NOT EXISTS exports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    ts TEXT NOT NULL,
    fmt TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS univ_gradebook (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    discipline TEXT NOT NULL,
    grp TEXT NOT NULL,
    module TEXT NOT NULL,
    student TEXT NOT NULL,
    score REAL,
    absences INTEGER,
    status TEXT,
    source TEXT NOT NULL,          -- api | xlsx
    synced_at TEXT NOT NULL,
    dates_json TEXT NOT NULL DEFAULT '{}',
    UNIQUE(discipline, grp, module, student)
);
CREATE TABLE IF NOT EXISTS univ_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    method TEXT NOT NULL,
    path TEXT NOT NULL,
    request TEXT,
    response TEXT,
    status_code INTEGER
);
"""


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


@contextmanager
def conn():
    config.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(config.DB_PATH)
    c.row_factory = sqlite3.Row
    try:
        yield c
        c.commit()
    finally:
        c.close()


def init():
    with conn() as c:
        c.executescript(SCHEMA)
        cols = {r[1] for r in c.execute("PRAGMA table_info(univ_gradebook)").fetchall()}
        if "dates_json" not in cols:
            c.execute("ALTER TABLE univ_gradebook ADD COLUMN dates_json TEXT NOT NULL DEFAULT '{}'")


# ---------- сессии ----------
def create_session() -> str:
    sid = uuid.uuid4().hex[:12]
    with conn() as c:
        c.execute("INSERT INTO sessions VALUES (?,?,?)", (sid, now(), secrets.token_urlsafe(8)))
    return sid


def session_exists(sid: str) -> bool:
    with conn() as c:
        return c.execute("SELECT 1 FROM sessions WHERE id=?", (sid,)).fetchone() is not None


def share_token(sid: str) -> str:
    with conn() as c:
        return c.execute("SELECT share_token FROM sessions WHERE id=?", (sid,)).fetchone()[0]


def session_by_token(token: str):
    with conn() as c:
        r = c.execute("SELECT id FROM sessions WHERE share_token=?", (token,)).fetchone()
        return r[0] if r else None


# ---------- версии ----------
def save_version(sid: str, payload: dict, source: str, comment: str = "") -> int:
    with conn() as c:
        n = c.execute("SELECT COALESCE(MAX(version_no),0)+1 FROM versions WHERE session_id=?", (sid,)).fetchone()[0]
        c.execute(
            "INSERT INTO versions(session_id,version_no,created_at,source,comment,payload) VALUES (?,?,?,?,?,?)",
            (sid, n, now(), source, comment, json.dumps(payload, ensure_ascii=False)),
        )
    return n


def list_versions(sid: str):
    with conn() as c:
        return [dict(r) for r in c.execute(
            "SELECT version_no, created_at, source, comment FROM versions WHERE session_id=? ORDER BY version_no DESC",
            (sid,))]


def load_version(sid: str, version_no: int | None = None):
    with conn() as c:
        if version_no is None:
            r = c.execute("SELECT payload FROM versions WHERE session_id=? ORDER BY version_no DESC LIMIT 1",
                          (sid,)).fetchone()
        else:
            r = c.execute("SELECT payload FROM versions WHERE session_id=? AND version_no=?",
                          (sid, version_no)).fetchone()
        return json.loads(r[0]) if r else None


# ---------- лимиты LLM ----------
def log_llm_call(sid, kind, model, ok, latency_ms, note=""):
    with conn() as c:
        c.execute("INSERT INTO llm_calls(session_id,ts,kind,model,ok,latency_ms,note) VALUES (?,?,?,?,?,?,?)",
                  (sid, now(), kind, model, int(ok), latency_ms, note))


def llm_calls_used(sid) -> int:
    since = (datetime.now() - timedelta(hours=config.LLM_LIMIT_WINDOW_HOURS)).isoformat(timespec="seconds")
    with conn() as c:
        return c.execute("SELECT COUNT(*) FROM llm_calls WHERE session_id=? AND ts>=?", (sid, since)).fetchone()[0]


def llm_stats(sid):
    with conn() as c:
        return [dict(r) for r in c.execute(
            "SELECT ts, kind, model, ok, latency_ms, note FROM llm_calls WHERE session_id=? ORDER BY id DESC LIMIT 20",
            (sid,))]


# ---------- экспорт ----------
def log_export(sid, fmt):
    with conn() as c:
        c.execute("INSERT INTO exports(session_id,ts,fmt) VALUES (?,?,?)", (sid, now(), fmt))


def export_count(sid) -> int:
    with conn() as c:
        return c.execute("SELECT COUNT(*) FROM exports WHERE session_id=?", (sid,)).fetchone()[0]