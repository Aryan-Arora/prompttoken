"""API keys for the usage-based API. Only a SHA-256 hash of each key is stored; the key itself is
shown once, when it is created."""

import hashlib
import secrets

from fastapi import Header, HTTPException

from .saved_runs import connection

PREFIX = "tks_"
MAX_ACTIVE_KEYS = 10


def _hash(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def create_key(user_id: str, name: str) -> dict:
    key = PREFIX + secrets.token_urlsafe(32)
    with connection() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT count(*) AS n FROM api_keys WHERE user_id = %s AND revoked_at IS NULL", (user_id,))
        if cur.fetchone()["n"] >= MAX_ACTIVE_KEYS:
            raise HTTPException(status_code=409, detail=f"You can have up to {MAX_ACTIVE_KEYS} active keys. Revoke one first.")
        cur.execute(
            """
            INSERT INTO api_keys (user_id, name, prefix, key_hash)
            VALUES (%s, %s, %s, %s)
            RETURNING id, name, prefix, created_at, last_used_at, revoked_at
            """,
            (user_id, name, key[:12], _hash(key)),
        )
        row = cur.fetchone()
    return {**row, "key": key}


def list_keys(user_id: str) -> list[dict]:
    with connection() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, name, prefix, created_at, last_used_at, revoked_at
            FROM api_keys WHERE user_id = %s ORDER BY created_at DESC
            """,
            (user_id,),
        )
        return list(cur.fetchall())


def revoke_key(user_id: str, key_id: str) -> bool:
    with connection() as conn, conn.cursor() as cur:
        cur.execute(
            "UPDATE api_keys SET revoked_at = now() WHERE id = %s AND user_id = %s AND revoked_at IS NULL",
            (key_id, user_id),
        )
        return cur.rowcount == 1


def revoke_presented(key_id: str) -> None:
    """Let the holder of a key end it, for example when a Mac signs out."""
    with connection() as conn, conn.cursor() as cur:
        cur.execute("UPDATE api_keys SET revoked_at = now() WHERE id = %s AND revoked_at IS NULL", (key_id,))


def lookup(key: str) -> dict | None:
    """The active key row for a presented key, or None. Touches last_used_at."""
    if not key.startswith(PREFIX) or len(key) > 100:
        return None
    with connection() as conn, conn.cursor() as cur:
        cur.execute(
            """
            UPDATE api_keys SET last_used_at = now()
            WHERE key_hash = %s AND revoked_at IS NULL
            RETURNING id, user_id
            """,
            (_hash(key),),
        )
        return cur.fetchone()


def delete_all(user_id: str) -> None:
    with connection() as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM api_keys WHERE user_id = %s", (user_id,))


def require_api_key(authorization: str | None = Header(default=None)) -> dict:
    """FastAPI dependency for /v1 routes: `Authorization: Bearer tks_...`."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Send an API key: Authorization: Bearer tks_...")
    row = lookup(authorization[7:].strip())
    if row is None:
        raise HTTPException(status_code=401, detail="This API key is not valid or was revoked.")
    return row
