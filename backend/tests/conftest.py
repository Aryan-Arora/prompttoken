import os

import psycopg
import pytest

# Importing app.auth normally loads the developer's local service settings.
# Tests use only the explicitly supplied disposable database and test doubles.
os.environ["PYTHON_DOTENV_DISABLED"] = "1"


@pytest.fixture(autouse=True)
def independent_request_budget():
    from app.limits import reset_rate_limits

    reset_rate_limits()


@pytest.fixture(autouse=True)
def private_stats(tmp_path_factory, monkeypatch):
    """Tests that call the MCP tools must not add to the developer's own counts."""
    monkeypatch.setenv("TOKSNIP_STATS_DB", str(tmp_path_factory.mktemp("stats") / "stats.db"))
    # Nor may any test reach the real server: sharing goes to a closed port unless a test says otherwise.
    monkeypatch.setenv("TOKSNIP_SHARE_URL", "http://127.0.0.1:9")
    for name in ("TOKSNIP_STATS", "TOKSNIP_SHARE", "DO_NOT_TRACK"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture(scope="session", autouse=True)
def neon_auth_tables():
    """The part of Neon's own sign-in schema that account deletion touches, copied from production."""
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        # The database tests skip themselves without it, which on CI would look like a pass.
        assert not os.getenv("GITHUB_ACTIONS"), "TEST_DATABASE_URL is not set"
        return
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute("""
            CREATE SCHEMA IF NOT EXISTS neon_auth;
            CREATE TABLE IF NOT EXISTS neon_auth."user" (id uuid PRIMARY KEY DEFAULT gen_random_uuid(), email text);
            CREATE TABLE IF NOT EXISTS neon_auth.session (
                token text, "userId" uuid REFERENCES neon_auth."user"(id) ON DELETE CASCADE);
            CREATE TABLE IF NOT EXISTS neon_auth.account (
                password text, "userId" uuid REFERENCES neon_auth."user"(id) ON DELETE CASCADE);
        """, prepare=False)
