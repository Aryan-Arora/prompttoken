import os
import uuid
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient

from app import api_keys, usage
from app.auth import get_current_user
from app.limits import reset_rate_limits
from app.main import app

MIGRATIONS = sorted((Path(__file__).parents[1] / "migrations").glob("*.sql"))

pytestmark = pytest.mark.skipif(
    not os.getenv("TEST_DATABASE_URL"),
    reason="TEST_DATABASE_URL is required for the disposable Postgres integration test",
)

TEXT = "Please kindly summarize the quarterly report in order to save everyone time. Thank you in advance."


@pytest.fixture
def db(monkeypatch):
    url = os.environ["TEST_DATABASE_URL"]
    with psycopg.connect(url, autocommit=True) as conn:
        for path in MIGRATIONS:
            sql = path.read_text()
            if conn.info.server_version >= 130000:  # gen_random_uuid is built in from Postgres 13
                sql = sql.replace("CREATE EXTENSION IF NOT EXISTS pgcrypto;", "")
            conn.execute(sql, prepare=False)
    monkeypatch.setenv("DATABASE_URL", url)
    reset_rate_limits()
    yield url
    app.dependency_overrides.clear()


def as_user(user_id):
    app.dependency_overrides[get_current_user] = lambda: {"sub": user_id}


def test_keys_usage_allowance_and_deletion(db, monkeypatch):
    client = TestClient(app)
    owner, other = f"owner-{uuid.uuid4()}", f"other-{uuid.uuid4()}"

    as_user(owner)
    created = client.post("/account/api-keys", json={"name": "laptop"})
    assert created.status_code == 201
    key = created.json()["key"]
    assert key.startswith("tks_") and created.json()["prefix"] == key[:12]
    listed = client.get("/account/api-keys").json()["keys"]
    assert len(listed) == 1 and "key" not in listed[0] and "key_hash" not in listed[0]
    with psycopg.connect(db) as conn:
        stored = conn.execute("SELECT key_hash FROM api_keys WHERE user_id = %s", (owner,)).fetchone()[0]
    assert key not in stored and len(stored) == 64

    app.dependency_overrides.clear()
    assert client.post("/v1/compress", json={"text": TEXT}).status_code == 401
    assert client.post("/v1/compress", json={"text": TEXT},
                       headers={"Authorization": "Bearer tks_made_up"}).status_code == 401
    reply = client.post("/v1/compress", json={"text": TEXT, "method": "rules"},
                        headers={"Authorization": f"Bearer {key}"})
    assert reply.status_code == 200 and reply.json()["tokens"]["gpt-4o"]["saved"] > 0

    as_user(owner)
    summary = client.get("/account/usage").json()
    saved = reply.json()["tokens"]["gpt-4o"]
    assert summary["requests"] == 1
    assert summary["tokens_saved"] == saved["saved"] and summary["by_source"][0]["source"] == "api"
    assert summary["api_allowance"]["used_this_month"] == saved["before"]
    assert client.get("/account/api-keys").json()["keys"][0]["last_used_at"] is not None

    as_user(other)
    assert client.get("/account/usage").json()["requests"] == 0
    assert client.delete(f"/account/api-keys/{listed[0]['id']}").status_code == 404

    monkeypatch.setenv("TOKSNIP_FREE_MONTHLY_TOKENS", str(saved["before"]))
    app.dependency_overrides.clear()
    over = client.post("/v1/compress", json={"text": TEXT}, headers={"Authorization": f"Bearer {key}"})
    assert over.status_code == 429 and "allowance" in over.json()["detail"]
    monkeypatch.delenv("TOKSNIP_FREE_MONTHLY_TOKENS")

    as_user(owner)
    assert client.delete(f"/account/api-keys/{listed[0]['id']}").status_code == 204
    app.dependency_overrides.clear()
    revoked = client.post("/v1/compress", json={"text": TEXT}, headers={"Authorization": f"Bearer {key}"})
    assert revoked.status_code == 401

    as_user(owner)
    assert client.delete("/account").status_code == 204
    with psycopg.connect(db) as conn:
        for table in ("api_keys", "usage_events"):
            assert conn.execute(f"SELECT count(*) FROM {table} WHERE user_id = %s", (owner,)).fetchone()[0] == 0


def test_website_usage_is_counted_only_for_a_verified_session(db, monkeypatch):
    client = TestClient(app)
    user = f"web-{uuid.uuid4()}"
    monkeypatch.setattr("app.routes.verify_access_token",
                        lambda token: {"sub": user} if token == "good" else (_ for _ in ()).throw(ValueError()))
    assert client.post("/compress", json={"text": TEXT}).status_code == 200
    assert client.post("/compress", json={"text": TEXT}, headers={"Authorization": "Bearer bad"}).status_code == 200
    assert client.post("/compress", json={"text": TEXT}, headers={"Authorization": "Bearer good"}).status_code == 200
    summary = usage.summary(user)
    assert summary["requests"] == 1 and summary["by_source"][0]["source"] == "web"


def test_key_limit(db):
    user = f"many-{uuid.uuid4()}"
    for i in range(api_keys.MAX_ACTIVE_KEYS):
        api_keys.create_key(user, f"k{i}")
    with pytest.raises(Exception) as caught:
        api_keys.create_key(user, "one too many")
    assert getattr(caught.value, "status_code", None) == 409


def test_audit_receipts_hash_the_text_and_survive_a_missing_migration(db):
    import hashlib

    client = TestClient(app)
    owner = f"audit-{uuid.uuid4()}"
    as_user(owner)
    key = client.post("/account/api-keys", json={"name": "ci"}).json()["key"]
    app.dependency_overrides.clear()
    reply = client.post("/v1/compress", json={"text": TEXT}, headers={"Authorization": f"Bearer {key}"}).json()
    receipt = reply["receipt"]
    assert receipt["original_sha256"] == hashlib.sha256(TEXT.encode()).hexdigest()
    assert receipt["compressed_sha256"] == hashlib.sha256(reply["compressed"].encode()).hexdigest()
    assert receipt["removed_spans"] >= 1 and receipt["engine_version"] not in ("", None)

    as_user(owner)
    rows = client.get("/account/audit").json()["receipts"]
    assert len(rows) == 1 and rows[0]["receipt_id"] == receipt["id"]
    assert rows[0]["original_sha256"] == receipt["original_sha256"] and rows[0]["source"] == "api"
    with psycopg.connect(db) as conn:  # no text anywhere in the row
        row = conn.execute("SELECT * FROM usage_events WHERE receipt_id = %s", (receipt["id"],)).fetchone()
    assert not any(isinstance(v, str) and "quarterly" in v for v in row)
    assert client.get("/account/audit?before=not-a-date").status_code == 400

    # Before migration 007 is applied, usage is still counted (without the receipt columns).
    plain = f"plain-{uuid.uuid4()}"
    with psycopg.connect(db, autocommit=True) as conn:
        conn.execute("ALTER TABLE usage_events RENAME COLUMN receipt_id TO receipt_id_hidden")
    try:
        usage.record(plain, "web", {"tokens": {"gpt-4o": {"before": 10, "after": 5}}}, "auto",
                     receipt={"id": str(uuid.uuid4())})
        with psycopg.connect(db) as conn:
            assert conn.execute("SELECT count(*) FROM usage_events WHERE user_id = %s", (plain,)).fetchone()[0] == 1
    finally:
        with psycopg.connect(db, autocommit=True) as conn:
            conn.execute("ALTER TABLE usage_events RENAME COLUMN receipt_id_hidden TO receipt_id")


def test_a_connected_mac_reads_its_account_and_ends_its_own_key(db):
    client = TestClient(app)
    owner, other = f"owner-{uuid.uuid4()}", f"other-{uuid.uuid4()}"
    keys = {}
    for user, name in ((owner, "Mac app: Desk"), (owner, "bot"), (other, "theirs")):
        as_user(user)
        keys[name] = client.post("/account/api-keys", json={"name": name}).json()
    app.dependency_overrides.clear()
    # 20:00 UTC two days ago is already the next day in India; the last row is outside a 7-day view.
    with psycopg.connect(db) as conn:
        for user, key, source, route, ago in (
            (owner, keys["bot"]["id"], "api", "logs", 2), (owner, None, "web", None, 2),
            (other, keys["theirs"]["id"], "api", "logs", 2), (owner, None, "web", "code", 20),
        ):
            conn.execute(
                """INSERT INTO usage_events (user_id, api_key_id, source, method, route, tokens_before, tokens_after, created_at)
                   VALUES (%s, %s, %s, 'rules', %s, 100, 40,
                           (date_trunc('day', now() AT TIME ZONE 'UTC') - make_interval(days => %s) + interval '20 hours') AT TIME ZONE 'UTC')""",
                (user, key, source, route, ago))
    mac = {"Authorization": f"Bearer {keys['Mac app: Desk']['key']}"}

    utc = client.get("/v1/usage?days=7", headers=mac).json()["rows"]
    assert [(r["source"], r["key_name"], r["route"], r["runs"], r["tokens_before"], r["tokens_after"]) for r in utc] == [
        ("api", "bot", "logs", 1, 100, 40), ("web", None, "rules", 1, 100, 40)]
    india = client.get("/v1/usage", params={"days": 7, "timezone": "Asia/Kolkata"}, headers=mac).json()["rows"]
    assert india[0]["day"] > utc[0]["day"]
    # The older name, which browsers on Macs in India may still send, gives the same days.
    old_name = client.get("/v1/usage", params={"days": 7, "timezone": "Asia/Calcutta"}, headers=mac)
    assert old_name.json()["rows"] == india
    assert client.get("/v1/usage?timezone=Mars/Base", headers=mac).status_code == 400
    assert client.get("/v1/usage?days=91", headers=mac).status_code == 422
    assert client.get("/v1/usage").status_code == 401

    assert client.delete("/v1/key", headers=mac).status_code == 204
    assert client.get("/v1/usage", headers=mac).status_code == 401
    still = {"Authorization": f"Bearer {keys['bot']['key']}"}
    assert client.get("/v1/usage", headers=still).status_code == 200  # only the key that was sent ends


def test_a_connected_mac_reads_its_plan_but_cannot_buy_one(db, monkeypatch):
    for name in ("DODO_PAYMENTS_API_KEY", "DODO_PAYMENTS_WEBHOOK_KEY", "DODO_PRODUCT_PRO"):
        monkeypatch.setenv(name, "x")
    monkeypatch.setenv("TOKSNIP_BILLING_PROVIDER", "dodo")
    client = TestClient(app)
    owner = f"owner-{uuid.uuid4()}"
    as_user(owner)
    mac = {"Authorization": f"Bearer {client.post('/account/api-keys', json={'name': 'Mac app: Desk'}).json()['key']}"}
    app.dependency_overrides.clear()

    free = client.get("/v1/plan", headers={**mac, "x-vercel-ip-country": "IN"})
    assert free.headers["cache-control"] == "private, no-store"
    body = free.json()
    assert body["country"] == "IN" and body["currencies"]["usd"] == ["pro"]
    assert body["mine"] == {"plan": "free", "own_plan": "free", "status": "none", "current_period_end": None,
                            "can_manage": False, "team_member": False, "monthly_tokens": 2_000_000,
                            "used_this_month": 0, "shared": False}
    with psycopg.connect(db) as conn:
        conn.execute("""INSERT INTO subscriptions (user_id, provider, customer_id, subscription_id, plan, status, current_period_end)
                        VALUES (%s, 'dodo', 'cus_1', %s, 'pro', 'active', now() + interval '20 days')""", (owner, owner))
    paid = client.get("/v1/plan", headers=mac).json()["mine"]
    assert paid["own_plan"] == "pro" and paid["monthly_tokens"] == 50_000_000 and paid["can_manage"] is True
    assert not any(word in str(paid) for word in ("cus_1", owner))

    assert client.get("/v1/plan").status_code == 401
    for action in ("checkout", "portal", "cancel"):
        reply = client.post(f"/account/billing/{action}", json={"plan": "pro"}, headers={**mac, "origin": "https://toksnip.com"})
        assert reply.status_code in (401, 403, 503)
