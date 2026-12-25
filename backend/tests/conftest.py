import pytest


@pytest.fixture(autouse=True)
def private_stats(tmp_path_factory, monkeypatch):
    """Tests that call the MCP tools must not add to the developer's own counts."""
    monkeypatch.setenv("TOKSNIP_STATS_DB", str(tmp_path_factory.mktemp("stats") / "stats.db"))
    monkeypatch.delenv("TOKSNIP_STATS", raising=False)
