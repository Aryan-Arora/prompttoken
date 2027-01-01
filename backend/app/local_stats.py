"""Counts of what Toksnip shortened on this computer, kept in one small SQLite file.

The Mac app and the MCP server both write here, so one screen (or `toksnip week`) can show the whole
machine. Each row holds a time, where the text was shortened, the kind of text, token counts and
warning codes. It never holds the text, a file name, a path or a command. This module sends nothing:
daily totals leave the computer only if the person switches on sharing (share.py). The hosted website
does not use this module.

Only the standard library is used. `record` never raises, because a lost count is better than a
failed compression. Reads never create the file; a file that cannot be read raises `sqlite3.Error`,
so a screen can say so instead of showing zero.
"""
from __future__ import annotations

import os
import re
import sqlite3
import sys
import time
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path

SOURCES = ("mcp", "app", "shortcut")
KEEP_DAYS = 366
SCHEMA_VERSION = 1
_BUSY_SECONDS = 2.0  # several servers can write at once; each write takes milliseconds
_NAME = re.compile(r"[^A-Za-z0-9._ -]+")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY,
    at INTEGER NOT NULL,
    source TEXT NOT NULL,
    client TEXT,
    route TEXT,
    tokenizer TEXT NOT NULL,
    tokens_before INTEGER NOT NULL,
    tokens_after INTEGER NOT NULL,
    warnings TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS runs_at ON runs (at);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


def path() -> Path:
    """Where the counts are kept. The same file for every Toksnip program of this user."""
    override = os.getenv("TOKSNIP_STATS_DB", "").strip()
    if override:
        return Path(override).expanduser()
    if sys.platform == "darwin":
        folder = Path.home() / "Library" / "Application Support" / "Toksnip"
    elif os.name == "nt":
        folder = Path(os.getenv("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / "Toksnip"
    else:
        folder = Path(os.getenv("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "toksnip"
    return folder / "stats.db"


def off_by_environment() -> bool:
    """TOKSNIP_STATS=off wins over the switch in the app."""
    return os.getenv("TOKSNIP_STATS", "").strip().lower() in ("0", "off", "false", "no")


def _writer() -> sqlite3.Connection:
    """Open for writing, creating the file and its tables if needed, inside a write transaction.
    Taking the write lock first makes it safe for two programs to create the file at once."""
    target = path()
    target.parent.mkdir(parents=True, exist_ok=True)
    # Made by hand so that only this user can read it; SQLite's own default follows the umask.
    os.close(os.open(target, os.O_RDWR | os.O_CREAT, 0o600))
    conn = sqlite3.connect(target, timeout=_BUSY_SECONDS, isolation_level=None)
    try:
        conn.execute("BEGIN IMMEDIATE")
        if conn.execute("PRAGMA user_version").fetchone()[0] < SCHEMA_VERSION:
            for statement in filter(str.strip, _SCHEMA.split(";")):
                conn.execute(statement)
            conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
    except BaseException:
        conn.close()
        raise
    return conn


def _read(sql: str, args: tuple = ()) -> list[sqlite3.Row]:
    target = path()
    try:
        if target.stat().st_size == 0:  # another program is creating it right now
            return []
    except FileNotFoundError:
        return []
    with closing(sqlite3.connect(f"{target.resolve().as_uri()}?mode=ro", uri=True, timeout=_BUSY_SECONDS)) as conn:
        conn.row_factory = sqlite3.Row
        if conn.execute("PRAGMA user_version").fetchone()[0] == 0:
            return []
        return conn.execute(sql, args).fetchall()


def _clean(name: str | None) -> str | None:
    """A program's own name, cut to something safe to print in a terminal."""
    return _NAME.sub("", str(name or "")).strip()[:40] or None


def enabled() -> bool:
    """Whether new runs are counted: on unless TOKSNIP_STATS or the app's switch turns it off."""
    if off_by_environment():
        return False
    return get_setting("enabled", "1") != "0"


def get_setting(key: str, default: str = "") -> str:
    rows = _read("SELECT value FROM settings WHERE key = ?", (key,))
    return rows[0]["value"] if rows else default


def set_setting(key: str, value: str) -> None:
    with closing(_writer()) as conn:
        conn.execute("INSERT INTO settings (key, value) VALUES (?, ?) "
                     "ON CONFLICT (key) DO UPDATE SET value = excluded.value", (key, value))
        conn.execute("COMMIT")


def record(source: str, route: str | None, tokenizer: str, before: int, after: int,
           warnings=(), client: str | None = None) -> bool:
    """Count one compression. `source` is one of SOURCES; `client` is the program that asked, such as
    "claude-code". Returns whether it was saved, and never raises."""
    try:
        if source not in SOURCES or not enabled():
            return False
        now = int(time.time())
        codes = ",".join(dict.fromkeys(c for c in map(_clean, warnings or ()) if c))
        with closing(_writer()) as conn:
            conn.execute(
                "INSERT INTO runs (at, source, client, route, tokenizer, tokens_before, tokens_after, warnings) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (now, source, _clean(client), _clean(route), str(tokenizer), int(before), int(after), codes))
            conn.execute("DELETE FROM runs WHERE at < ?", (now - KEEP_DAYS * 86400,))
            conn.execute("COMMIT")
        return True
    except Exception:
        return False


def _since(days: int) -> str:
    return (date.today() - timedelta(days=max(1, days) - 1)).isoformat()


def daily(days: int = 7) -> list[dict]:
    """Totals per local day, source and client for the last `days` days, today included, oldest first.
    Days without a run are left out."""
    rows = _read(
        "SELECT date(at, 'unixepoch', 'localtime') AS day, source, client, COUNT(*) AS runs, "
        "SUM(tokens_before) AS tokens_before, SUM(tokens_after) AS tokens_after "
        "FROM runs WHERE day >= ? GROUP BY day, source, client ORDER BY day, source, client", (_since(days),))
    return [dict(row) for row in rows]


def utc_days(since: int) -> list[dict]:
    """Totals per UTC day, source and client for runs at or after `since` (seconds), oldest first."""
    rows = _read(
        "SELECT date(at, 'unixepoch') AS day, source, client, COUNT(*) AS runs, "
        "SUM(tokens_before) AS tokens_before, SUM(tokens_after) AS tokens_after "
        "FROM runs WHERE at >= ? GROUP BY day, source, client ORDER BY day, source, client", (since,))
    return [dict(row) for row in rows]


def by_route(days: int = 7) -> list[dict]:
    """Totals per kind of text over the same days as `daily`, most tokens saved first."""
    rows = _read(
        "SELECT route, COUNT(*) AS runs, SUM(tokens_before) AS tokens_before, SUM(tokens_after) AS tokens_after "
        "FROM runs WHERE date(at, 'unixepoch', 'localtime') >= ? GROUP BY route "
        "ORDER BY SUM(tokens_before - tokens_after) DESC, route", (_since(days),))
    return [dict(row) for row in rows]


def recent(limit: int = 50, before_id: int | None = None, warned_only: bool = False) -> list[dict]:
    """Single runs, newest first. Pass the last row's id as `before_id` for the next page."""
    rows = _read(
        "SELECT * FROM runs WHERE (? IS NULL OR id < ?) AND (? = 0 OR warnings <> '') ORDER BY id DESC LIMIT ?",
        (before_id, before_id, int(warned_only), max(1, min(limit, 200))))
    return [{**dict(row), "warnings": [c for c in row["warnings"].split(",") if c]} for row in rows]


def warned(days: int = 7) -> int:
    """How many runs in the same days as `daily` had a warning."""
    rows = _read("SELECT COUNT(*) AS runs FROM runs WHERE warnings <> '' "
                 "AND date(at, 'unixepoch', 'localtime') >= ?", (_since(days),))
    return rows[0]["runs"] if rows else 0


def clear() -> None:
    """Delete every counted run. Settings stay."""
    if not path().exists():
        return
    with closing(_writer()) as conn:
        conn.execute("DELETE FROM runs")
        conn.execute("COMMIT")
        conn.execute("VACUUM")
