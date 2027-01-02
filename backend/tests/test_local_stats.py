import os
import sqlite3
import stat
import subprocess
import sys
import time
from datetime import date, timedelta
from pathlib import Path

import pytest

from app import local_stats

BACKEND = Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def db(tmp_path, monkeypatch):
    target = tmp_path / "folder" / "stats.db"
    monkeypatch.setenv("TOKSNIP_STATS_DB", str(target))
    monkeypatch.delenv("TOKSNIP_STATS", raising=False)
    return target


def test_reads_do_not_create_the_file(db):
    assert local_stats.daily() == local_stats.recent() == local_stats.by_route() == []
    assert local_stats.warned() == 0
    assert local_stats.enabled()
    local_stats.clear()
    assert not db.parent.exists()


def test_totals_are_split_by_source_and_client():
    assert local_stats.record("mcp", "logs", "gpt-4o", 1000, 100, client="claude-code")
    assert local_stats.record("mcp", "logs", "gpt-4o", 500, 400, client="cursor")
    assert local_stats.record("mcp", "code", "gpt-4o", 10, 10, client="cursor")
    assert local_stats.record("app", "prose", "gpt-4o", 50, 40, ["possible_meaning_change"])
    today = date.today().isoformat()
    assert [(r["day"], r["source"], r["client"], r["runs"], r["tokens_before"], r["tokens_after"])
            for r in local_stats.daily()] == [
        (today, "app", None, 1, 50, 40),
        (today, "mcp", "claude-code", 1, 1000, 100),
        (today, "mcp", "cursor", 2, 510, 410),
    ]
    assert [r["route"] for r in local_stats.by_route()] == ["logs", "prose", "code"]


def test_recent_pages_and_filters():
    for n in range(5):
        local_stats.record("shortcut", "rules", "gpt-4o", 10 + n, 9, ["risky_items_removed"] if n == 1 else [])
    first = local_stats.recent(limit=2)
    assert [r["tokens_before"] for r in first] == [14, 13]
    assert [r["tokens_before"] for r in local_stats.recent(before_id=first[-1]["id"])] == [12, 11, 10]
    assert [r["warnings"] for r in local_stats.recent(warned_only=True)] == [["risky_items_removed"]]
    assert local_stats.warned() == 1


@pytest.mark.skipif(not hasattr(time, "tzset"), reason="needs tzset")
def test_days_are_local(monkeypatch):
    monkeypatch.setenv("TZ", "Asia/Kolkata")
    time.tzset()
    try:
        # 20:00 UTC is 01:30 the next day in India.
        now = 1798228800 + 20 * 3600  # 2026-12-25 20:00 UTC
        monkeypatch.setattr(local_stats.time, "time", lambda: now)
        monkeypatch.setattr(local_stats, "_since", lambda days: "2026-12-01")
        local_stats.record("app", "logs", "gpt-4o", 10, 5)
        assert local_stats.daily()[0]["day"] == "2026-12-26"
    finally:
        monkeypatch.undo()
        time.tzset()


def test_only_the_asked_days_and_old_rows_go(db):
    local_stats.record("app", "logs", "gpt-4o", 10, 5)
    noon = int(time.time())
    with sqlite3.connect(db) as conn:
        for days in (6, 7, 400):
            conn.execute("INSERT INTO runs (at, source, tokenizer, tokens_before, tokens_after) VALUES (?, 'app', 'x', 1, 1)",
                         (noon - days * 86400,))
    assert sum(r["runs"] for r in local_stats.daily(7)) == 2
    assert local_stats.daily(7)[0]["day"] == (date.today() - timedelta(days=6)).isoformat()
    local_stats.record("app", "logs", "gpt-4o", 10, 5)
    assert len(local_stats.recent()) == 4  # the 400-day-old row is gone


def test_switches(monkeypatch):
    local_stats.set_setting("enabled", "0")
    assert not local_stats.record("app", "logs", "gpt-4o", 10, 5)
    local_stats.set_setting("enabled", "1")
    assert local_stats.record("app", "logs", "gpt-4o", 10, 5)
    monkeypatch.setenv("TOKSNIP_STATS", "off")
    assert not local_stats.enabled()
    assert not local_stats.record("app", "logs", "gpt-4o", 10, 5)
    assert len(local_stats.recent()) == 1  # what was counted before stays
    local_stats.clear()
    assert local_stats.recent() == []


def test_record_never_raises(db, monkeypatch):
    assert not local_stats.record("website", "logs", "gpt-4o", 10, 5)
    assert not local_stats.record("app", "logs", "gpt-4o", None, 5)
    db.parent.mkdir(exist_ok=True)
    db.write_bytes(b"not a database" * 100)
    assert not local_stats.record("app", "logs", "gpt-4o", 10, 5)
    with pytest.raises(sqlite3.Error):
        local_stats.daily()
    monkeypatch.setenv("TOKSNIP_STATS_DB", str(db / "impossible" / "stats.db"))
    assert not local_stats.record("app", "logs", "gpt-4o", 10, 5)


def test_client_names_are_cleaned():
    local_stats.record("mcp", "logs", "gpt-4o", 10, 5, client="cursor\x1b[31m\n" + "x" * 100)
    client = local_stats.recent()[0]["client"]
    assert client.startswith("cursor31m") and len(client) == 40


@pytest.mark.skipif(os.name == "nt", reason="POSIX permissions")
def test_only_the_user_can_read_the_file(db):
    local_stats.record("app", "logs", "gpt-4o", 10, 5)
    assert stat.S_IMODE(db.stat().st_mode) == 0o600


def test_many_programs_can_create_and_write_at_once():
    code = "from app import local_stats as s\nprint(sum(s.record('mcp','logs','gpt-4o',10,5) for _ in range(20)))"
    running = [subprocess.Popen([sys.executable, "-c", code], cwd=BACKEND, stdout=subprocess.PIPE, text=True)
               for _ in range(6)]
    assert [p.communicate(timeout=60)[0].strip() for p in running] == ["20"] * 6
    assert local_stats.daily()[0]["runs"] == 120
