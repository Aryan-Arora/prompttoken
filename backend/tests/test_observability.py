import logging

from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_health_and_readiness_endpoints():
    health = client.get("/health")
    ready = client.get("/ready")

    assert health.status_code == 200
    assert health.json() == {"status": "ok"}
    assert ready.status_code == 200
    assert ready.json() == {
        "status": "ready",
        "checks": {"api": "ok", "tokenizers": "ok"},
    }
    assert health.headers["X-Request-ID"]
    assert ready.headers["X-Request-ID"]


def test_error_logs_never_include_prompt_or_authorization(caplog):
    prompt_marker = "PRIVATE_PROMPT_MARKER_61c5"
    token_marker = "PRIVATE_TOKEN_MARKER_948a"

    with caplog.at_level(logging.WARNING, logger="toksnip.api"):
        invalid_prompt = client.post(
            "/compress",
            json={"text": prompt_marker, "method": "not-a-method"},
        )
        invalid_token = client.get(
            "/account",
            headers={"Authorization": f"Bearer {token_marker}"},
        )

    assert invalid_prompt.status_code == 422
    # CI intentionally has no Neon credentials, so account auth may be
    # unavailable (503) before it can reject the invalid token (401). This
    # test is concerned with log privacy in both configurations.
    assert invalid_token.status_code in {401, 503}
    logged = "\n".join(record.getMessage() for record in caplog.records)
    assert '"event":"http_error"' in logged
    assert '"route":"/compress"' in logged
    assert '"route":"/account"' in logged
    assert prompt_marker not in logged
    assert token_marker not in logged
