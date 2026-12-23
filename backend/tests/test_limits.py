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


def test_a_made_up_authorization_header_does_not_buy_a_fresh_allowance(monkeypatch):
    monkeypatch.setenv("TOKSNIP_RATE_LIMIT_REQUESTS", "2")
    codes = [client.get("/account", headers={"Authorization": f"Bearer made-up-{i}"}).status_code
             for i in range(4)]
    assert codes[-1] == 429 and codes[-2] == 429


def test_each_network_address_has_its_own_allowance(monkeypatch):
    monkeypatch.setenv("TOKSNIP_RATE_LIMIT_REQUESTS", "1")
    first = client.get("/benchmark/results", headers={"x-forwarded-for": "198.51.100.1"})
    other = client.get("/benchmark/results", headers={"x-forwarded-for": "198.51.100.2"})
    again = client.get("/benchmark/results", headers={"x-forwarded-for": "198.51.100.1"})
    assert (first.status_code, other.status_code, again.status_code) == (200, 200, 429)


def test_default_limits_fit_a_200k_character_prompt_and_a_saved_copy(monkeypatch):
    monkeypatch.delenv("TOKSNIP_MAX_REQUEST_BYTES")
    from app import limits

    assert limits.DEFAULT_MAX_REQUEST_BYTES >= 600_000 + 2_000
    assert limits.DEFAULT_MAX_SAVE_BYTES > 3 * limits.DEFAULT_MAX_REQUEST_BYTES
    big = client.post("/lint", json={"text": "नमस्ते " * 20000})
    assert big.status_code == 200


def test_compress_that_takes_too_long_returns_a_clear_504(monkeypatch):
    import time

    from app import services

    monkeypatch.setenv("TOKSNIP_COMPRESS_TIMEOUT_SECONDS", "1")
    monkeypatch.setattr(services, "compress_prompt", lambda **kw: time.sleep(2))
    response = client.post("/compress", json={"text": "hello there"})
    assert response.status_code == 504
    assert "too long" in response.json()["detail"]


def test_text_over_the_character_limit_is_a_clear_400(monkeypatch):
    monkeypatch.delenv("TOKSNIP_MAX_REQUEST_BYTES")
    response = client.post("/compress", json={"text": "a " * 160_000, "method": "rules"})
    assert response.status_code == 400 and "limit is 300,000" in response.json()["detail"]
