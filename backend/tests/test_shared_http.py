"""FastAPI side of the shared API/MCP fixtures (see tests/shared_fixtures.py)."""
import pytest
from fastapi.testclient import TestClient

from app.main import app

from .shared_fixtures import cases, comparable, ids

client = TestClient(app)


@pytest.mark.parametrize("case", cases("compress"), ids=ids(cases("compress")))
def test_http_compress_matches_the_shared_answer(case):
    reply = client.post("/compress", json=case["request"])
    assert reply.status_code == 200, reply.text
    assert comparable(reply.json()) == case["expected"]


@pytest.mark.parametrize("case", cases("analyze"), ids=ids(cases("analyze")))
def test_http_analyze_matches_the_shared_answer(case):
    reply = client.post("/tokenize", json=case["request"])
    assert reply.json()["results"] == case["expected"]["results"]
    assert client.post("/lint", json={"text": case["request"]["text"]}).json() == case["expected"]["lint"]


@pytest.mark.parametrize("case", cases("error"), ids=ids(cases("error")))
def test_http_refuses_the_same_input(case):
    reply = client.post("/compress", json=case["request"])
    assert reply.status_code == case["status"]
    assert case["message"] in reply.text


@pytest.mark.parametrize("case", cases("bad_span"), ids=ids(cases("bad_span")))
def test_http_v1_warns_about_a_span_that_does_not_fit(case):
    # Known difference: v1 always accepted these, so it warns; MCP refuses them.
    reply = client.post("/compress", json=case["request"])
    assert reply.status_code == 200
    assert "protected_span_out_of_range" in [w["code"] for w in reply.json()["warnings"]]
