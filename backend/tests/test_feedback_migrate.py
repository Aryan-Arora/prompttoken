import os
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient

from app import feedback, migrate
from app.limits import reset_rate_limits
from app.main import app

ORIGIN = {"Origin": "https://toksnip.vercel.app"}


def test_clean_rejects_empty_and_long_messages():
    with pytest.raises(ValueError):
        feedback.clean("bug", "home", "   ", None)
    with pytest.raises(ValueError):
        feedback.clean("bug", "home", "x" * 2001, None)
    assert feedback.clean("weird", "nowhere", " hi ", "") == {
        "kind": "other", "page": "other", "message": "hi", "contact": None}


def test_feedback_without_database_says_so(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    reset_rate_limits()
    r = TestClient(app).post("/feedback", json={"kind": "bug", "message": "it broke"}, headers=ORIGIN)
    assert r.status_code == 503


def test_feedback_needs_the_site_origin(monkeypatch):
    reset_rate_limits()
    r = TestClient(app).post("/feedback", json={"message": "hi"}, headers={"Origin": "https://evil.example"})
    assert r.status_code == 403


def test_listing_feedback_needs_the_admin_token(monkeypatch):
    monkeypatch.setenv("TOKSNIP_ADMIN_TOKEN", "a" * 32)
    assert TestClient(app).get("/feedback").status_code == 401


def test_migrations_are_rerunnable_and_ordered():
    names = [p.name for p in sorted(migrate.MIGRATIONS.glob("*.sql"))]
    assert names == sorted(names) and names[-1] == "009_shared_savings.sql"
    for path in migrate.MIGRATIONS.glob("*.sql"):
        for line in path.read_text().splitlines():
            stmt = line.strip().upper()
            if stmt.startswith(("CREATE TABLE", "CREATE INDEX", "CREATE UNIQUE INDEX")):
                assert "IF NOT EXISTS" in stmt, f"{path.name}: {line}"


def test_migrate_without_url_is_a_no_op(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert migrate.main(["--allow-missing"]) == 0
    assert migrate.main([]) == 1


@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="needs TEST_DATABASE_URL")
def test_migrate_applies_once_and_feedback_round_trips(monkeypatch):
    url = os.environ["TEST_DATABASE_URL"]
    first = migrate.run(url)
    assert migrate.run(url) == []
    assert "008_feedback.sql" in first or first == []
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("TOKSNIP_ADMIN_TOKEN", "b" * 32)
    reset_rate_limits()
    client = TestClient(app)
    r = client.post("/feedback", json={"kind": "idea", "page": "compress", "message": "dark mode please"},
                    headers=ORIGIN)
    assert r.status_code == 201
    items = client.get("/feedback", headers={"Authorization": "Bearer " + "b" * 32}).json()["items"]
    assert items[0]["message"] == "dark mode please" and items[0]["signed_in"] is False
    with psycopg.connect(url) as conn:
        conn.execute("DELETE FROM feedback WHERE message = 'dark mode please'")
