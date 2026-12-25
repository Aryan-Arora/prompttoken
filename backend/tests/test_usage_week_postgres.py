"""The "tokens saved this week" counts, against a disposable Postgres."""
import uuid
from datetime import datetime, timezone

import psycopg
from fastapi.testclient import TestClient

from app import usage
from app.main import app

from .test_api_keys_usage_postgres import as_user, db, pytestmark  # noqa: F401 (fixture and skip rule)

NOW = datetime(2026, 12, 23, 20, 0, tzinfo=timezone.utc)  # Wednesday 20:00 UTC, already Thursday in Kolkata


def add(db, user, when, before, after, source="web"):
    with psycopg.connect(db, autocommit=True) as conn:
        conn.execute(
            "INSERT INTO usage_events (user_id, source, method, tokens_before, tokens_after, created_at) "
            "VALUES (%s, %s, 'auto', %s, %s, %s)", (user, source, before, after, when))


def test_week_starts_on_monday_in_the_readers_time_zone(db):
    user = f"week-{uuid.uuid4()}"
    add(db, user, "2026-12-13T23:00Z", 9000, 0)            # two weeks back in UTC, last week in Kolkata
    add(db, user, "2026-12-16T12:00Z", 1000, 600)          # last week in both
    add(db, user, "2026-12-20T19:00Z", 500, 200)           # Sunday in UTC, Monday 00:30 in Kolkata
    add(db, user, "2026-12-22T10:00Z", 300, 100, "api")    # Tuesday
    add(db, user, "2026-12-22T11:00Z", 100, 110)           # Tuesday, grew by 10
    add(db, f"other-{uuid.uuid4()}", "2026-12-22T10:00Z", 7777, 0)

    utc = usage.week(user, "UTC", NOW)
    assert (utc["week_start"], utc["today"]) == ("2026-12-21", "2026-12-23")
    assert utc["this_week"] == {"requests": 2, "tokens_before": 400, "tokens_after": 210, "tokens_saved": 190}
    assert utc["last_week"]["tokens_saved"] == 700
    assert [d["tokens_saved"] for d in utc["by_day"]] == [0, 190, 0]
    assert {s["source"]: s["tokens_saved"] for s in utc["by_source"]} == {"web": -10, "api": 200}

    kolkata = usage.week(user, "Asia/Kolkata", NOW)
    assert (kolkata["week_start"], kolkata["today"]) == ("2026-12-21", "2026-12-24")
    assert [d["tokens_saved"] for d in kolkata["by_day"]] == [300, 190, 0, 0]
    assert kolkata["last_week"]["tokens_saved"] == 9400


def test_week_across_a_clock_change(db):
    user = f"dst-{uuid.uuid4()}"
    add(db, user, "2026-10-26T03:30Z", 10, 0)  # New York: Sunday 23:30 before its clocks change
    add(db, user, "2026-10-26T04:30Z", 20, 0)  # Monday 00:30, summer time
    add(db, user, "2026-11-02T04:30Z", 40, 0)  # Sunday 23:30, winter time
    week = usage.week(user, "America/New_York", datetime(2026, 11, 2, 4, 45, tzinfo=timezone.utc))
    assert week["week_start"] == "2026-10-26" and len(week["by_day"]) == 7
    assert week["this_week"]["tokens_saved"] == 60 and week["last_week"]["tokens_saved"] == 10


def test_week_endpoint(db):
    client = TestClient(app)
    assert client.get("/account/usage/week").status_code in (401, 503)
    user = f"empty-{uuid.uuid4()}"
    as_user(user)
    empty = client.get("/account/usage/week?tz=Asia/Calcutta").json()
    assert empty["timezone"] == "Asia/Calcutta" and empty["this_week"]["requests"] == 0
    assert client.get("/account/usage/week?tz=Mars/Olympus").json()["timezone"] == "UTC"
    assert client.get("/account/usage/week", params={"tz": "bad zone;"}).status_code == 422
