from app.main import app


def test_public_http_routes_are_frozen():
    schema = app.openapi()
    methods_by_path = {
        path: sorted(method for method in operations if method != "parameters")
        for path, operations in schema["paths"].items()
    }

    assert methods_by_path == {
        "/account": ["delete", "get"],
        "/account/dashboard": ["get"],
        "/account/api-keys": ["get", "post"],
        "/account/api-keys/{key_id}": ["delete"],
        "/account/billing": ["get"],
        "/account/billing/checkout": ["post"],
        "/account/billing/portal": ["post"],
        "/account/billing/cancel": ["post"],
        "/account/team": ["get"],
        "/account/team/invites": ["post"],
        "/account/team/join": ["post"],
        "/account/team/leave": ["post"],
        "/account/team/members/{member_id}": ["delete"],
        "/account/shared-savings": ["delete", "get"],
        "/account/shared-savings/code": ["post"],
        "/account/usage": ["get"],
        "/account/usage/week": ["get"],
        "/account/audit": ["get"],
        "/account/settings": ["get", "put"],
        "/account/runs": ["get", "post"],
        "/account/runs/{run_id}": ["delete", "get"],
        "/benchmark": ["post"],
        "/benchmark/results": ["get"],
        "/benchmark/results/{name}": ["get"],
        "/benchmark/runs/{job_id}": ["get"],
        "/billing/plans": ["get"],
        "/compress": ["post"],
        "/health": ["get"],
        "/lint": ["post"],
        "/ready": ["get"],
        "/tokenize": ["post"],
        "/tokenizers": ["get"],
        "/v1/compress": ["post"],
        "/v1/key": ["delete"],
        "/v1/plan": ["get"],
        "/v1/usage": ["get"],
    }


def test_public_request_models_are_frozen():
    schemas = app.openapi()["components"]["schemas"]

    assert schemas["CompressRequest"]["required"] == ["text"]
    assert schemas["CompressRequest"]["properties"]["method"]["default"] == "rules"
    assert schemas["CompressRequest"]["properties"]["level"]["default"] == "medium"
    assert schemas["RunRequest"]["properties"]["n"] == {
        "default": 50,
        "maximum": 500.0,
        "minimum": 5.0,
        "title": "N",
        "type": "integer",
    }
    assert schemas["SavedRunRequest"]["required"] == [
        "kind",
        "title",
        "original_text",
        "result",
    ]
