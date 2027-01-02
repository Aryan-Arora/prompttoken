from contextlib import nullcontext

from fastapi.testclient import TestClient

from app import saved_runs
from app.auth import get_current_user
from app.main import app


client = TestClient(app)


def test_api_declares_frozen_v1_contract():
    response = client.get("/health")

    assert app.openapi()["info"]["version"] == "1.0.0"
    assert response.headers["X-Toksnip-API-Version"] == "1"


def test_cors_allows_only_production_and_local_origins():
    allowed = [
        "https://toksnip.com",
        "https://www.toksnip.com",
        "https://toksnip.vercel.app",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]
    headers = {"Access-Control-Request-Method": "POST"}

    for origin in allowed:
        response = client.options(
            "/tokenize", headers={**headers, "Origin": origin}
        )
        assert response.status_code == 200
        assert response.headers["Access-Control-Allow-Origin"] == origin

    for origin in ("https://example.com", "http://toksnip.com", "https://toksnip.com.example.com"):
        denied = client.options("/tokenize", headers={**headers, "Origin": origin})
        assert denied.status_code == 400
        assert "Access-Control-Allow-Origin" not in denied.headers


def test_account_mutations_reject_untrusted_browser_origin(monkeypatch):
    called = []
    app.dependency_overrides[get_current_user] = lambda: {"sub": "user-123"}
    monkeypatch.setattr(
        saved_runs,
        "delete_all_runs",
        lambda user_id: called.append(user_id),
    )
    monkeypatch.setattr("app.usage.delete_all", lambda user_id: None)
    monkeypatch.setattr("app.api_keys.delete_all", lambda user_id: None)
    try:
        response = client.delete(
            "/account", headers={"Origin": "https://malicious.example"}
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 403
    assert response.json() == {"detail": "Origin is not allowed."}
    assert called == []


def test_account_mutations_allow_trusted_and_non_browser_clients(monkeypatch):
    called = []
    app.dependency_overrides[get_current_user] = lambda: {"sub": "user-123"}
    monkeypatch.setattr(
        saved_runs,
        "delete_all_runs",
        lambda user_id: called.append(user_id),
    )
    monkeypatch.setattr(saved_runs, "account_transaction", nullcontext)
    monkeypatch.setattr("app.billing.has_paid_plan", lambda user_id, **kwargs: False)
    for name in ("usage.delete_all", "api_keys.delete_all", "billing.delete", "account_settings.delete",
                 "teams.delete_all", "shared_savings.delete_all"):
        monkeypatch.setattr(f"app.{name}", lambda user_id: None)
    monkeypatch.setattr("app.identity.delete", lambda user_id: None)
    try:
        trusted = [
            client.delete("/account", headers={"Origin": origin})
            for origin in ("https://toksnip.com", "https://www.toksnip.com", "https://toksnip.vercel.app")
        ]
        api_client = client.delete("/account")
    finally:
        app.dependency_overrides.clear()

    assert [response.status_code for response in trusted] == [204] * 3
    assert api_client.status_code == 204
    assert called == ["user-123"] * 4
