"""The account page's one request answers exactly what the separate addresses answer."""
import os
import subprocess
import sys
import uuid
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient

from app import usage
from app.auth import get_current_user
from app.main import app

URL = os.getenv("TEST_DATABASE_URL")
SEPARATE = {
    "/account": "", "/account/usage/week": "?tz=Asia/Kolkata", "/account/usage": "?days=30", "/account/settings": "",
    "/account/shared-savings": "?days=30", "/account/api-keys": "", "/account/billing": "", "/billing/plans": "",
    "/account/team": "", "/account/audit": "?limit=100", "/account/runs": "",
}


@pytest.fixture
def client(monkeypatch):
    if not URL:
        pytest.skip("needs TEST_DATABASE_URL")
    monkeypatch.setenv("DATABASE_URL", URL)
    from app import migrate

    migrate.run(URL)
    user = {"sub": str(uuid.uuid4()), "email": "someone@example.com"}
    app.dependency_overrides[get_current_user] = lambda: user
    yield TestClient(app), user["sub"]
    app.dependency_overrides.pop(get_current_user)


def test_same_answers_as_the_separate_addresses_on_one_connection(client, monkeypatch):
    http, user_id = client
    usage.record(user_id, "web", {"tokens": {"gpt-4o": {"before": 100, "after": 60}}}, "rules")
    http.post("/account/api-keys", json={"name": "laptop"}, headers={"Origin": "https://toksnip.com"})
    separate = {path: http.get(path + query) for path, query in SEPARATE.items()}

    opened = []
    connect = psycopg.connect
    monkeypatch.setattr(psycopg, "connect", lambda *a, **k: opened.append(1) or connect(*a, **k))
    reply = http.get("/account/dashboard?tz=Asia/Kolkata")

    assert reply.status_code == 200 and len(opened) == 1
    assert reply.json()["parts"] == {p: {"status": r.status_code, "body": r.json()} for p, r in separate.items()}
    assert separate["/account/usage"].json()["tokens_saved"] == 40


def test_one_failing_part_leaves_the_others(client, monkeypatch):
    from app import shared_savings

    def broken(user_id, days):
        with shared_savings.connection() as conn:
            conn.execute("SELECT * FROM no_such_table")

    monkeypatch.setattr(shared_savings, "for_account", broken)
    parts = client[0].get("/account/dashboard").json()["parts"]
    assert parts.pop("/account/shared-savings")["status"] == 503
    assert {part["status"] for part in parts.values()} == {200}


def test_starting_the_api_does_not_load_the_model_packages():
    """transformers and numpy are for models only. In the hosted bundle they made every start slow."""
    code = "import sys, app.main; print([m for m in ('transformers', 'numpy', 'torch') if m in sys.modules])"
    out = subprocess.run([sys.executable, "-c", code], cwd=Path(__file__).resolve().parents[1],
                         capture_output=True, text=True, timeout=120)
    assert out.stdout.strip() == "[]", out.stdout + out.stderr[-1000:]
