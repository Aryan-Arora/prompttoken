import os
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient

from app import events
from app.limits import reset_rate_limits
from app.main import app

MIGRATIONS = sorted((Path(__file__).parents[1] / "migrations").glob("*.sql"))
ADMIN = "a" * 32


def test_clean_keeps_only_allow_listed_coarse_values():
    name, props = events.clean("compress", {"method": "auto", "level": "medium", "saved": 37.4,
                                            "text": "my secret prompt", "route": "<script>"})
    assert name == "compress" and props == {"method": "auto", "level": "medium", "saved": "25-49"}
    assert events.clean("anything_else", {"a": 1}) is None
    assert events.clean("upload_file", "not a dict") == ("upload_file", {})


def test_saved_buckets():
    assert [events.saved_bucket(x) for x in (0, 0.5, 5, 10, 49.9, 74, 99, "x")] == \
        ["0", "0", "1-9", "10-24", "25-49", "50-74", "75-100", "0"]


def test_events_never_fail_the_page_without_a_database(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    reset_rate_limits()
    client = TestClient(app)
    assert client.post("/events", json={"name": "compress", "props": {"method": "auto"}}).status_code == 204
    assert client.post("/events", json={"name": "unknown"}).status_code == 204
    big = client.post("/events", content=b'{"name":"compress","props":{"x":"' + b"a" * 5000 + b'"}}',
                      headers={"content-type": "application/json"})
    assert big.status_code == 413
    other = client.post("/events", json={"name": "compress"}, headers={"origin": "https://evil.example"})
    assert other.status_code == 403


def test_summary_needs_the_admin_token(monkeypatch):
    client = TestClient(app)
    monkeypatch.delenv("TOKSNIP_ADMIN_TOKEN", raising=False)
    assert client.get("/events/summary").status_code == 401
    monkeypatch.setenv("TOKSNIP_ADMIN_TOKEN", "short")
    assert client.get("/events/summary", headers={"authorization": "Bearer short"}).status_code == 401
    monkeypatch.setenv("TOKSNIP_ADMIN_TOKEN", ADMIN)
    assert client.get("/events/summary", headers={"authorization": "Bearer wrong"}).status_code == 401


@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="needs TEST_DATABASE_URL")
def test_events_are_daily_counters(monkeypatch):
    url = os.environ["TEST_DATABASE_URL"]
    with psycopg.connect(url, autocommit=True) as conn:
        for path in MIGRATIONS:
            sql = path.read_text()
            if conn.info.server_version >= 130000:
                sql = sql.replace("CREATE EXTENSION IF NOT EXISTS pgcrypto;", "")
            conn.execute(sql, prepare=False)
        conn.execute("DELETE FROM product_events")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("TOKSNIP_ADMIN_TOKEN", ADMIN)
    reset_rate_limits()
    client = TestClient(app)
    for _ in range(3):
        client.post("/events", json={"name": "compress", "props": {"method": "auto", "saved": 60, "text": "x"}})
    client.post("/events", json={"name": "upload_file", "props": {"type": "pdf"}})
    with psycopg.connect(url) as conn:
        rows = conn.execute("SELECT name, props, count FROM product_events ORDER BY name").fetchall()
    assert rows == [("compress", {"method": "auto", "saved": "50-74"}, 3), ("upload_file", {"type": "pdf"}, 1)]
    summary = client.get("/events/summary?days=7", headers={"authorization": f"Bearer {ADMIN}"}).json()
    assert summary["totals"] == {"compress": 3, "upload_file": 1}
