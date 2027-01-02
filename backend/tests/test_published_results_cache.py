from fastapi.testclient import TestClient

from app.main import app


def test_only_found_benchmark_results_are_cached_by_the_host():
    client = TestClient(app)
    listing = client.get("/benchmark/results")
    name = listing.json()["results"][0]["name"]
    assert "s-maxage" in listing.headers["cache-control"]
    assert "s-maxage" in client.get(f"/benchmark/results/{name}").headers["cache-control"]
    assert "cache-control" not in client.get("/benchmark/results/missing.json").headers
