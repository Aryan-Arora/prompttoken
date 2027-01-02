"""Persistence for user-saved prompt analysis and compression results."""

import json
import os
from contextlib import contextmanager
from contextvars import ContextVar

import psycopg
from fastapi import HTTPException
from psycopg.rows import dict_row


# The database is shared by everyone, so one account may not fill it. Sizes are as stored, compressed.
MAX_SAVED_RUNS = 1000
MAX_SAVED_BYTES = 25 * 1024 * 1024

_shared = ContextVar("shared_connection", default=None)


@contextmanager
def one_connection():
    """Every connection() inside this block uses the same connection. Opening one takes several trips
    to the database, so a page that reads many things should do it once."""
    with connection() as conn:
        conn.autocommit = True  # each connection() block below is then its own transaction
        token = _shared.set(conn)
        try:
            yield
        finally:
            _shared.reset(token)


@contextmanager
def connection():
    shared = _shared.get()
    if shared is not None:
        try:
            with shared.transaction():
                yield shared
        except psycopg.Error as exc:
            raise HTTPException(status_code=503, detail="Saved work is temporarily unavailable.") from exc
        return
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise HTTPException(status_code=503, detail="Saved work is not configured.")
    try:
        with psycopg.connect(database_url, row_factory=dict_row) as conn:
            yield conn
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Saved work is temporarily unavailable.") from exc


def list_runs(
    user_id: str, limit: int = 20, cursor: str | None = None
) -> tuple[list[dict], str | None]:
    with connection() as conn, conn.cursor() as cur:
        if cursor is None:
            cur.execute(
                """
                SELECT id, kind, title, created_at, updated_at
                FROM prompt_runs
                WHERE user_id = %s
                ORDER BY created_at DESC, id DESC
                LIMIT %s
                """,
                (user_id, limit + 1),
            )
        else:
            cur.execute(
                """
                SELECT id, kind, title, created_at, updated_at
                FROM prompt_runs
                WHERE user_id = %s
                  AND (created_at, id) < (
                      SELECT created_at, id
                      FROM prompt_runs
                      WHERE id = %s AND user_id = %s
                  )
                ORDER BY created_at DESC, id DESC
                LIMIT %s
                """,
                (user_id, cursor, user_id, limit + 1),
            )
        rows = list(cur.fetchall())
        next_cursor = str(rows[limit - 1]["id"]) if len(rows) > limit else None
        return rows[:limit], next_cursor


def get_run(user_id: str, run_id: str) -> dict | None:
    with connection() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, kind, title, original_text, result, created_at, updated_at
            FROM prompt_runs
            WHERE id = %s AND user_id = %s
            """,
            (run_id, user_id),
        )
        return cur.fetchone()


def create_run(user_id: str, kind: str, title: str, original_text: str, result: dict) -> dict:
    with connection() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT count(*) AS items, coalesce(sum(pg_column_size(original_text) + pg_column_size(result)), 0) AS bytes
            FROM prompt_runs WHERE user_id = %s
            """,
            (user_id,),
        )
        used = cur.fetchone()
        if used["items"] >= MAX_SAVED_RUNS or used["bytes"] >= MAX_SAVED_BYTES:
            raise HTTPException(status_code=409, detail="Your saved work is full. Delete some saved items, then save again.")
        cur.execute(
            """
            INSERT INTO prompt_runs (user_id, kind, title, original_text, result)
            VALUES (%s, %s, %s, %s, %s::jsonb)
            RETURNING id, kind, title, original_text, result, created_at, updated_at
            """,
            (user_id, kind, title, original_text, json.dumps(result)),
        )
        return cur.fetchone()


def delete_run(user_id: str, run_id: str) -> bool:
    with connection() as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM prompt_runs WHERE id = %s AND user_id = %s", (run_id, user_id))
        return cur.rowcount == 1


def delete_all_runs(user_id: str) -> int:
    """Delete every saved prompt owned by one account and return the row count."""
    with connection() as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM prompt_runs WHERE user_id = %s", (user_id,))
        return cur.rowcount
