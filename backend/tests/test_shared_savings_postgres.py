"""Shared savings and the owner page on the server, against a disposable Postgres."""
import uuid
from datetime import datetime, timedelta, timezone

import psycopg
import pytest
from fastapi.testclient import TestClient

from app import limits, owner, shared_savings
from app.main import app

from .test_api_keys_usage_postgres import as_user, db, pytestmark  # noqa: F401 (fixture and skip rule)

TODAY = datetime.now(timezone.utc).date()


@pytest.fixture
def client(db):  # noqa: F811
    with psycopg.connect(db, autocommit=True) as conn:
        conn.execute("TRUNCATE shared_computers, shared_savings, shared_codes, usage_events, product_events")
    return TestClient(app)


def day(app_name="codex", runs=2, saved=500, when=TODAY):
    return {"day": str(when), "app": app_name, "runs": runs, "tokens_saved": saved}


def send(client, computer, *days):
    limits.reset_rate_limits()
    return client.post("/shared-savings", json={"id": computer, "days": list(days)})


def stored(db):  # noqa: F811
    with psycopg.connect(db) as conn:
        return conn.execute("SELECT day, app, runs, tokens_saved FROM shared_savings ORDER BY day, app").fetchall()


def test_a_day_is_updated_not_added(client, db):  # noqa: F811
    computer = str(uuid.uuid4())
    assert send(client, computer, day(runs=2, saved=500)).status_code == 204
    send(client, computer, day(runs=5, saved=900), day("cursor", 1, -20))
    send(client, computer, day(runs=2, saved=500))  # an older message arriving late
    assert stored(db) == [(TODAY, "codex", 5, 900), (TODAY, "cursor", 1, -20)]
    with psycopg.connect(db) as conn:
        assert computer not in str(conn.execute("SELECT * FROM shared_computers").fetchall())


def test_implausible_numbers_are_capped_and_old_or_future_days_dropped(client, db):  # noqa: F811
    computer = str(uuid.uuid4())
    send(client, computer, day(runs=1, saved=10**12), day("cursor", 10**9, 10**12),
         day("other", 1, 5, TODAY - timedelta(days=40)), day("other", 1, 5, TODAY + timedelta(days=3)))
    assert stored(db) == [(TODAY, "codex", 1, shared_savings.MAX_SAVED_PER_RUN),
                          (TODAY, "cursor", shared_savings.MAX_RUNS, shared_savings.MAX_SAVED)]


def test_what_is_refused(client):
    computer = str(uuid.uuid4())
    assert send(client, "my-laptop", day()).status_code == 422
    assert send(client, computer, day("my-app")).status_code == 422
    assert send(client, computer).status_code == 422
    assert client.post("/shared-savings", json={"id": computer, "days": [day()]},
                       headers={"origin": "https://evil.example"}).status_code == 403
    assert client.post("/shared-savings", content=b"x" * 30_000).status_code == 413


def test_sharing_has_its_own_smaller_rate_limit(client):
    limits.reset_rate_limits()
    body = {"id": str(uuid.uuid4()), "days": [day()]}
    codes = [client.post("/shared-savings", json=body).status_code for _ in range(12)]
    assert codes == [204] * 10 + [429] * 2
    assert client.post("/lint", json={"text": "hello"}).status_code == 200  # the rest of the site is unaffected


def test_connecting_a_computer_to_an_account(client, db):  # noqa: F811
    me, other, computer = f"me-{uuid.uuid4()}", f"other-{uuid.uuid4()}", str(uuid.uuid4())
    as_user(me)
    first = client.post("/account/shared-savings/code").json()["code"]
    code = client.post("/account/shared-savings/code").json()["code"]
    assert code.isalnum() and code not in str(psycopg.connect(db).execute("SELECT * FROM shared_codes").fetchall())
    link = lambda c: client.post("/shared-savings/connect", json={"id": computer, "code": c}).status_code
    assert [link(first), link(code), link(code)] == [404, 204, 404]  # replaced, good, already used
    send(client, computer, day(runs=3, saved=700))
    mine = client.get("/account/shared-savings").json()
    assert (mine["computers"], mine["runs"], mine["tokens_saved"]) == (1, 3, 700)
    assert mine["by_app"] == [{"app": "codex", "runs": 3, "tokens_saved": 700}]
    assert client.get("/account/usage").json()["tokens_saved"] == 0  # never mixed with the server's own count
    as_user(other)
    assert client.get("/account/shared-savings").json()["computers"] == 0
    as_user(me)
    assert client.delete("/account/shared-savings").status_code == 204
    assert client.get("/account/shared-savings").json()["computers"] == 0 and len(stored(db)) == 1


def test_an_expired_code_is_refused(client, db):  # noqa: F811
    code = shared_savings.create_code("someone")["code"]
    with psycopg.connect(db, autocommit=True) as conn:
        conn.execute("UPDATE shared_codes SET expires_at = now() - interval '1 second'")
    assert client.post("/shared-savings/connect", json={"id": str(uuid.uuid4()), "code": code}).status_code == 404


def test_deleting_shared_data(client, db):  # noqa: F811
    anonymous, linked, user = str(uuid.uuid4()), str(uuid.uuid4()), f"gone-{uuid.uuid4()}"
    for computer in (anonymous, linked):
        send(client, computer, day())
    client.post("/shared-savings/connect", json={"id": linked, "code": shared_savings.create_code(user)["code"]})
    as_user(user)
    assert client.delete("/account").status_code == 204
    assert len(stored(db)) == 1
    assert client.post("/shared-savings/delete", json={"id": anonymous}).status_code == 204
    assert stored(db) == []


def test_only_the_owner_can_read_the_owner_page(client, monkeypatch):
    assert client.get("/owner/savings").status_code in (401, 503)
    as_user("aryan")
    monkeypatch.delenv("TOKSNIP_OWNER_USER_IDS", raising=False)
    assert client.get("/owner/savings").status_code == 404 and client.get("/account").json()["owner"] is False
    monkeypatch.setenv("TOKSNIP_OWNER_USER_IDS", " , aryan-2")
    assert client.get("/owner/savings").status_code == 404
    monkeypatch.setenv("TOKSNIP_OWNER_USER_IDS", "aryan-2, aryan")
    reply = client.get("/owner/savings")
    assert reply.status_code == 200 and "no-store" in reply.headers["cache-control"]
    assert client.get("/account").json()["owner"] is True


def test_owner_totals_keep_each_source_apart(client, db):  # noqa: F811
    now = datetime.now(timezone.utc)
    with psycopg.connect(db, autocommit=True) as conn:
        for user, source, before, after, when in (
                ("a", "web", 1000, 400, now), ("a", "api", 300, 100, now), ("b", "web", 100, 110, now),
                ("c", "api", 5000, 0, now - timedelta(days=60))):
            conn.execute("INSERT INTO usage_events (user_id, source, method, tokens_before, tokens_after, created_at) "
                         "VALUES (%s, %s, 'auto', %s, %s, %s)", (user, source, before, after, when))
        for props, count in (('{"signed_in": "no"}', 4), ('{"signed_in": "yes"}', 9), ('{"level": "medium"}', 2)):
            conn.execute("INSERT INTO product_events (day, name, props, count) VALUES (%s, 'compress', %s, %s)",
                         (TODAY, props, count))
    send(client, str(uuid.uuid4()), day(runs=2, saved=800), day("claude-code", 1, 100))
    send(client, str(uuid.uuid4()), day(runs=1, saved=50))
    result = owner.summary(30)
    counted, shared = result["period"]["counted"], result["period"]["shared"]
    assert (counted["people"], counted["runs"], counted["tokens_saved"]) == (2, 3, 790)
    assert counted["web"] == {"people": 2, "runs": 2, "tokens_saved": 590}
    assert counted["api"] == {"people": 1, "runs": 1, "tokens_saved": 200}
    assert (shared["computers"], shared["runs"], shared["tokens_saved"], shared["largest_computer"]) == (2, 4, 950, 900)
    assert shared["by_app"][0] == {"app": "codex", "computers": 2, "runs": 3, "tokens_saved": 850}
    assert result["period"]["signed_out_runs"] == 6
    assert result["all_time"]["counted"]["people"] == 3 and result["all_time"]["counted"]["tokens_saved"] == 5790
    assert len(result["daily"]) == 30
    assert result["daily"][-1] == {"day": str(TODAY), "web": 590, "api": 200, "shared": 950, "signed_out_runs": 6}
