import os
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient

from app import account_settings, pricing, weekly_email
from app.auth import get_current_user
from app.limits import reset_rate_limits
from app.main import app

MIGRATIONS = sorted((Path(__file__).parents[1] / "migrations").glob("*.sql"))
ORIGIN = {"Origin": "http://localhost:5173"}


# --- No database needed ---------------------------------------------------------------------------

def test_compose_says_money_and_has_the_unsubscribe_link():
    summary = {"tokens_saved": 2_000_000, "tokens_before": 8_000_000, "requests": 1234}
    settings = {"price_model": "gpt-5", "price_per_million": 1.25}
    msg = weekly_email.compose(summary, settings, "https://x/unsub?token=abc")
    assert msg["subject"] == "You saved $2.50 with Toksnip this week" and msg["dollars"] == 2.5
    assert "25% shorter" in msg["text"] and "1,234 compressions" in msg["text"]
    assert "https://x/unsub?token=abc" in msg["text"] and "https://x/unsub?token=abc" in msg["html"]
    tiny = weekly_email.compose({"tokens_saved": 50, "tokens_before": 100, "requests": 1}, settings, "u")
    assert tiny["subject"] == "You saved 50 tokens with Toksnip this week"


def test_compose_escapes_html():
    msg = weekly_email.compose({"tokens_saved": 1, "tokens_before": 2, "requests": 1},
                               {"price_model": None, "price_per_million": 1}, 'u"><script>')
    assert "<script>" not in msg["html"]


def test_cron_needs_the_secret(monkeypatch):
    monkeypatch.delenv("CRON_SECRET", raising=False)
    client = TestClient(app)
    assert client.get("/cron/weekly-email").status_code == 503
    monkeypatch.setenv("CRON_SECRET", "s" * 32)
    assert client.get("/cron/weekly-email").status_code == 401
    assert client.get("/cron/weekly-email", headers={"Authorization": "Bearer wrong"}).status_code == 401


def test_default_price_and_presets():
    assert account_settings.public(None) == {"price_model": "gpt-5", "price_per_million": 1.25,
                                             "weekly_email": False, "email": None}
    models = {p["model"] for p in pricing.presets()}
    assert {"gpt-5", "claude-sonnet-5-5"} <= models


# --- With Postgres --------------------------------------------------------------------------------

needs_db = pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="needs TEST_DATABASE_URL")


@pytest.fixture
def db(monkeypatch):
    url = os.environ["TEST_DATABASE_URL"]
    with psycopg.connect(url, autocommit=True) as conn:
        for path in MIGRATIONS:
            sql = path.read_text()
            if conn.info.server_version >= 130000:
                sql = sql.replace("CREATE EXTENSION IF NOT EXISTS pgcrypto;", "")
            conn.execute(sql, prepare=False)
        conn.execute("DELETE FROM account_settings")
        conn.execute("DELETE FROM usage_events WHERE user_id LIKE 'wk-%'")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("RESEND_API_KEY", "re_test")
    monkeypatch.setenv("TOKSNIP_EMAIL_FROM", "Toksnip <hi@example.com>")
    monkeypatch.setenv("CRON_SECRET", "c" * 32)
    reset_rate_limits()
    yield url
    app.dependency_overrides.clear()


def as_user(user_id, email=None):
    app.dependency_overrides[get_current_user] = lambda: {"sub": user_id, "email": email}


def add_usage(url, user_id, before, after):
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute("INSERT INTO usage_events (user_id, source, method, tokens_before, tokens_after) "
                     "VALUES (%s, 'api', 'auto', %s, %s)", (user_id, before, after))


@needs_db
def test_settings_price_and_dashboard_money(db):
    client = TestClient(app)
    as_user("wk-1", "a@example.com")
    add_usage(db, "wk-1", 3_000_000, 1_000_000)
    body = client.get("/account/settings").json()
    assert body["price_model"] == "gpt-5" and body["weekly_email_available"] and body["email_on_account"]
    assert client.get("/account/usage").json()["money"]["dollars_saved"] == 2.5
    assert client.put("/account/settings", json={"price_model": "claude-sonnet-5-5"}, headers=ORIGIN).json()[
        "price_per_million"] == 2.0
    assert client.get("/account/usage").json()["money"]["dollars_saved"] == 4.0
    typed = client.put("/account/settings", json={"price_per_million": 3}, headers=ORIGIN).json()
    assert typed == {"price_model": None, "price_per_million": 3.0, "weekly_email": False, "email": None}
    assert client.put("/account/settings", json={"price_model": "nope"}, headers=ORIGIN).status_code == 400


@needs_db
def test_weekly_email_opt_in_send_once_and_unsubscribe(db):
    client = TestClient(app)
    as_user("wk-2", "b@example.com")
    add_usage(db, "wk-2", 4_000_000, 2_000_000)
    as_user("wk-3", None)
    assert client.put("/account/settings", json={"weekly_email": True}, headers=ORIGIN).status_code == 400
    as_user("wk-2", "b@example.com")
    on = client.put("/account/settings", json={"weekly_email": True}, headers=ORIGIN).json()
    assert on["weekly_email"] and on["email"] == "b@example.com"
    as_user("wk-4", "quiet@example.com")  # opted in but no compressions this week: no email
    client.put("/account/settings", json={"weekly_email": True}, headers=ORIGIN)

    outbox = []
    result = weekly_email.run(send_fn=lambda to, msg, link: outbox.append((to, msg, link)))
    assert result == {"sent": 1, "skipped": 1, "failed": 0, "configured": True}
    to, msg, link = outbox[0]
    assert to == "b@example.com" and msg["subject"] == "You saved $2.50 with Toksnip this week"
    assert weekly_email.run(send_fn=lambda *a: outbox.append(a))["sent"] == 0  # not twice in a week

    token = link.split("token=")[1]
    assert client.post(f"/email/unsubscribe?token={token}").json() == {"unsubscribed": True}
    as_user("wk-2", "b@example.com")
    after = client.get("/account/settings").json()
    assert after["weekly_email"] is False and after["email"] is None  # the address is not kept
    assert client.get("/email/unsubscribe?token=bad").status_code == 404


@needs_db
def test_failed_send_is_retried_and_cron_route_runs(db, monkeypatch):
    as_user("wk-5", "c@example.com")
    add_usage(db, "wk-5", 1000, 500)
    client = TestClient(app)
    client.put("/account/settings", json={"weekly_email": True}, headers=ORIGIN)

    def boom(*_):
        raise OSError("down")

    assert weekly_email.run(send_fn=boom)["failed"] == 1
    monkeypatch.setattr(weekly_email, "send", lambda *a: None)
    reply = client.get("/cron/weekly-email", headers={"Authorization": "Bearer " + "c" * 32})
    assert reply.json() == {"sent": 1, "skipped": 0, "failed": 0, "configured": True}


@needs_db
def test_account_deletion_removes_settings(db):
    as_user("wk-6", "d@example.com")
    client = TestClient(app)
    client.put("/account/settings", json={"weekly_email": True}, headers=ORIGIN)
    assert client.delete("/account", headers=ORIGIN).status_code == 204
    with psycopg.connect(db) as conn:
        assert conn.execute("SELECT count(*) FROM account_settings WHERE user_id = 'wk-6'").fetchone()[0] == 0
