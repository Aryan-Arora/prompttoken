import pytest
from fastapi.testclient import TestClient

from app.limits import reset_rate_limits
from app.main import app


client = TestClient(app)


@pytest.fixture(autouse=True)
def isolated_limits(monkeypatch):
    reset_rate_limits()
    monkeypatch.setenv("TOKSNIP_MAX_REQUEST_BYTES", "160")
    monkeypatch.setenv("TOKSNIP_RATE_LIMIT_REQUESTS", "100")
    monkeypatch.setenv("TOKSNIP_RATE_LIMIT_WINDOW_SECONDS", "60")
    yield
    reset_rate_limits()


def test_oversized_declared_body_returns_413():
    response = client.post("/lint", json={"text": "x" * 300})

    assert response.status_code == 413
    assert response.json()["detail"] == "Request body exceeds the 160-byte limit."


def test_burst_returns_429_with_retry_after(monkeypatch):
    monkeypatch.setenv("TOKSNIP_RATE_LIMIT_REQUESTS", "2")

    first = client.post("/lint", json={"text": "first"})
    second = client.get("/benchmark/results")
    limited = client.get("/account")

    assert first.status_code == 200
    assert second.status_code == 200
    assert limited.status_code == 429
    assert limited.json() == {"detail": "Too many requests. Try again later."}
    assert limited.headers["Retry-After"] == "60"


def test_health_checks_are_not_rate_limited(monkeypatch):
    monkeypatch.setenv("TOKSNIP_RATE_LIMIT_REQUESTS", "1")

    assert client.get("/health").status_code == 200
    assert client.get("/health").status_code == 200
    assert client.get("/ready").status_code == 200
