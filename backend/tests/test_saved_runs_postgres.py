import os
import uuid
from pathlib import Path

import psycopg
import pytest
from fastapi import HTTPException

from app import saved_runs


MIGRATION = Path(__file__).parents[1] / "migrations" / "001_prompt_runs.sql"

pytestmark = pytest.mark.skipif(
    not os.getenv("TEST_DATABASE_URL"),
    reason="TEST_DATABASE_URL is required for the disposable Postgres integration test",
)


def test_real_migration_and_saved_run_crud(monkeypatch):
    database_url = os.environ["TEST_DATABASE_URL"]
    owner_id = f"integration-owner-{uuid.uuid4()}"
    other_id = f"integration-other-{uuid.uuid4()}"
    with psycopg.connect(database_url, autocommit=True) as conn:
        conn.execute(MIGRATION.read_text(), prepare=False)

    monkeypatch.setenv("DATABASE_URL", database_url)
    try:
        owner_run = saved_runs.create_run(
            owner_id,
            "analysis",
            "Tokenizer review",
            "private owner prompt",
            {"tokens": 7, "tokenizer": "gpt-4o"},
        )
        owner_run_2 = saved_runs.create_run(
            owner_id,
            "compression",
            "Compression review",
            "second private owner prompt",
            {"saved": 4},
        )
        other_run = saved_runs.create_run(
            other_id,
            "compression",
            "Other user's run",
            "private other prompt",
            {"saved": 3},
        )
        assert owner_run["kind"] == "analysis"
        assert owner_run["result"] == {"tokens": 7, "tokenizer": "gpt-4o"}
        owner_page, next_cursor = saved_runs.list_runs(owner_id, limit=1)
        second_page, final_cursor = saved_runs.list_runs(
            owner_id, limit=1, cursor=next_cursor
        )
        assert {run["id"] for run in owner_page + second_page} == {
            owner_run["id"],
            owner_run_2["id"],
        }
        assert next_cursor == str(owner_page[0]["id"])
        assert final_cursor is None
        assert "original_text" not in owner_page[0]
        assert "result" not in owner_page[0]
        assert saved_runs.get_run(owner_id, str(other_run["id"])) is None
        assert saved_runs.get_run(owner_id, str(owner_run["id"]))["result"] == {
            "tokens": 7,
            "tokenizer": "gpt-4o",
        }
        assert saved_runs.delete_run(other_id, str(owner_run["id"])) is False
        assert saved_runs.delete_all_runs(owner_id) == 2
        assert saved_runs.list_runs(owner_id) == ([], None)
        assert saved_runs.get_run(other_id, str(other_run["id"]))["original_text"] == (
            "private other prompt"
        )
    finally:
        with psycopg.connect(database_url, autocommit=True) as conn:
            conn.execute(
                "DELETE FROM prompt_runs WHERE user_id IN (%s, %s)",
                (owner_id, other_id),
            )


def test_one_account_cannot_fill_the_database(monkeypatch):
    database_url = os.environ["TEST_DATABASE_URL"]
    with psycopg.connect(database_url, autocommit=True) as conn:
        conn.execute(MIGRATION.read_text(), prepare=False)
    monkeypatch.setenv("DATABASE_URL", database_url)
    user, other = f"full-{uuid.uuid4()}", f"other-{uuid.uuid4()}"
    save = lambda who: saved_runs.create_run(who, "analysis", "t", os.urandom(2000).hex(), {"tokens": 1})
    try:
        for limit, value in (("MAX_SAVED_RUNS", 1), ("MAX_SAVED_BYTES", 2000)):
            with monkeypatch.context() as patch:
                patch.setattr(saved_runs, limit, value)
                run = save(user)
                with pytest.raises(HTTPException) as refused:
                    save(user)
                assert refused.value.status_code == 409
                save(other)  # someone else's space is their own
                saved_runs.delete_all_runs(other)
                saved_runs.delete_run(user, str(run["id"]))
                saved_runs.delete_run(user, str(save(user)["id"]))
    finally:
        saved_runs.delete_all_runs(user)
        saved_runs.delete_all_runs(other)
