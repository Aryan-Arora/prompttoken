from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_api_declares_frozen_v1_contract():
    response = client.get("/health")

    assert app.openapi()["info"]["version"] == "1.0.0"
    assert response.headers["X-Toksnip-API-Version"] == "1"


def test_cors_allows_only_production_and_local_origins():
    allowed = [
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

    denied = client.options(
        "/tokenize", headers={**headers, "Origin": "https://example.com"}
    )
    assert denied.status_code == 400
    assert "Access-Control-Allow-Origin" not in denied.headers
