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
