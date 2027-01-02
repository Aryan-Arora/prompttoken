from contextlib import nullcontext

from fastapi.testclient import TestClient

from app import saved_runs
from app.auth import get_current_user
from app.main import app


client = TestClient(app)


def test_account_routes_require_sign_in():
    assert client.get("/account").status_code == 401
    assert client.delete("/account").status_code == 401
    assert client.get("/account/runs").status_code == 401
    assert client.post("/account/runs", json={}).status_code == 401


def test_account_routes_scope_saved_work_to_token_subject(monkeypatch):
    seen = []
    app.dependency_overrides[get_current_user] = lambda: {
        "sub": "user-123",
        "email": "developer@example.com",
    }

    monkeypatch.setattr(
        saved_runs,
        "list_runs",
        lambda user_id, limit, cursor: seen.append(("list", user_id, limit, cursor))
        or ([], None),
    )
    monkeypatch.setattr(
        saved_runs,
        "get_run",
        lambda user_id, run_id: seen.append(("get", user_id, run_id))
        or {
            "id": run_id,
            "kind": "analysis",
            "title": "Token review",
            "original_text": "Keep this prompt private.",
            "result": {"tokens": 5},
        },
    )
    monkeypatch.setattr(
        saved_runs,
        "create_run",
        lambda user_id, kind, title, original_text, result: seen.append(
            ("create", user_id, kind, title, original_text, result)
        ) or {"id": "run-1", "kind": kind, "title": title},
    )
    monkeypatch.setattr(
        saved_runs,
        "delete_run",
        lambda user_id, run_id: seen.append(("delete", user_id, run_id)) or True,
    )
    monkeypatch.setattr(
        saved_runs,
        "delete_all_runs",
        lambda user_id: seen.append(("delete_all", user_id)) or 2,
    )
    monkeypatch.setattr(saved_runs, "account_transaction", nullcontext)
    monkeypatch.setattr("app.billing.has_paid_plan", lambda user_id, **kwargs: False)
    for name in ("usage.delete_all", "api_keys.delete_all", "billing.delete", "account_settings.delete",
                 "teams.delete_all", "shared_savings.delete_all"):
        monkeypatch.setattr(f"app.{name}", lambda user_id: None)
    monkeypatch.setattr("app.identity.delete", lambda user_id: seen.append(("sign_in", user_id)))

    try:
        assert client.get("/account").json() == {
            "id": "user-123",
            "email": "developer@example.com",
            "owner": False,
        }
        assert client.get("/account/runs?limit=10").json() == {
            "runs": [],
            "next_cursor": None,
        }
        run_id = "0d9ccfa8-fd64-48ee-a896-4f3f16871ddb"
        opened = client.get(f"/account/runs/{run_id}")
        assert opened.json()["original_text"] == "Keep this prompt private."
        saved = client.post(
            "/account/runs",
            json={
                "kind": "analysis",
                "title": "  Token review  ",
                "original_text": "Keep this prompt private.",
                "result": {"tokens": 5},
            },
        )
        assert saved.status_code == 201
        assert saved.json()["title"] == "Token review"
        deleted = client.delete(f"/account/runs/{run_id}")
        assert deleted.status_code == 204
        account_deleted = client.delete("/account")
        assert account_deleted.status_code == 204
    finally:
        app.dependency_overrides.clear()

    assert seen[0] == ("list", "user-123", 10, None)
    assert seen[1][0:2] == ("get", "user-123")
    assert seen[2][0:4] == ("create", "user-123", "analysis", "Token review")
    assert seen[3][0:2] == ("delete", "user-123")
    assert seen[4:] == [("delete_all", "user-123"), ("sign_in", "user-123")]


def test_saved_run_rejects_blank_title():
    app.dependency_overrides[get_current_user] = lambda: {"sub": "user-123"}
    try:
        response = client.post(
            "/account/runs",
            json={"kind": "analysis", "title": "   ", "original_text": "prompt", "result": {}},
        )
        assert response.status_code == 422
    finally:
        app.dependency_overrides.clear()
