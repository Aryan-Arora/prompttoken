"""The server side of opt-in sharing (see share.py for what a computer sends).

Anyone can post to this endpoint, so the numbers are treated as claims: they have their own tables, are
capped per run and per day, accept only recent days, and are never added to the server's own counts.
"""
import hashlib
import secrets
from datetime import date, datetime, timedelta, timezone

from fastapi import HTTPException

from .saved_runs import connection

APPS = ("claude-code", "codex", "cursor", "mac-app", "other")
MAX_DAYS_BACK = 31
MAX_RUNS = 5_000               # per computer, app and day
MAX_SAVED_PER_RUN = 1_000_000  # the longest log the tools accept is 2 million characters
MAX_SAVED = 50_000_000         # per computer, app and day
CODE_MINUTES = 15


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def record(computer: str, days, today: date | None = None) -> int:
    """Store daily totals and return how many were kept. Sending a day again updates it."""
    today = today or datetime.now(timezone.utc).date()
    rows = {}
    for item in days:
        # A computer's clock can be a little ahead; older days than MAX_DAYS_BACK are not accepted.
        if not today - timedelta(days=MAX_DAYS_BACK) <= item.day <= today + timedelta(days=1):
            continue
        runs = min(item.runs, MAX_RUNS)
        most = min(MAX_SAVED, runs * MAX_SAVED_PER_RUN)
        rows[(item.day, item.app)] = (runs, max(-most, min(most, item.tokens_saved)))
    if not rows:
        return 0
    key = _hash(computer)
    with connection() as conn, conn.cursor() as cur:
        cur.execute("INSERT INTO shared_computers (id_hash) VALUES (%s) "
                    "ON CONFLICT (id_hash) DO UPDATE SET last_sent_at = now()", (key,))
        # A day's total only grows, so the message with more runs is the newer one, whatever order they arrive in.
        cur.executemany(
            """
            INSERT INTO shared_savings (id_hash, day, app, runs, tokens_saved) VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (id_hash, day, app) DO UPDATE SET runs = EXCLUDED.runs, tokens_saved = EXCLUDED.tokens_saved
            WHERE EXCLUDED.runs >= shared_savings.runs
            """,
            [(key, day, app, runs, saved) for (day, app), (runs, saved) in sorted(rows.items())])
    return len(rows)


def delete_computer(computer: str) -> None:
    with connection() as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM shared_computers WHERE id_hash = %s", (_hash(computer),))


def create_code(user_id: str) -> dict:
    """A one-time code for `toksnip share connect`. A new one replaces the account's earlier code."""
    code = secrets.token_hex(12)  # letters and digits only: a leading dash would look like an option
    with connection() as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM shared_codes WHERE user_id = %s OR expires_at < now()", (user_id,))
        cur.execute("INSERT INTO shared_codes (code_hash, user_id, expires_at) "
                    "VALUES (%s, %s, now() + make_interval(mins => %s))", (_hash(code), user_id, CODE_MINUTES))
    return {"code": code, "minutes": CODE_MINUTES}


def connect(computer: str, code: str) -> None:
    with connection() as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM shared_codes WHERE code_hash = %s AND expires_at >= now() RETURNING user_id",
                    (_hash(code),))
        row = cur.fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="That code is wrong, already used or expired.")
        cur.execute("INSERT INTO shared_computers (id_hash, user_id) VALUES (%s, %s) "
                    "ON CONFLICT (id_hash) DO UPDATE SET user_id = EXCLUDED.user_id", (_hash(computer), row["user_id"]))


def disconnect(user_id: str) -> None:
    """The computers go on sharing without a link to the account."""
    with connection() as conn, conn.cursor() as cur:
        cur.execute("UPDATE shared_computers SET user_id = NULL WHERE user_id = %s", (user_id,))


def for_account(user_id: str, days: int = 30) -> dict:
    with connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT count(*) AS n FROM shared_computers WHERE user_id = %s", (user_id,))
        computers = cur.fetchone()["n"]
        cur.execute(
            """
            SELECT app, sum(runs)::bigint AS runs, sum(tokens_saved)::bigint AS tokens_saved
            FROM shared_savings JOIN shared_computers USING (id_hash)
            WHERE user_id = %s AND day > (now() AT TIME ZONE 'UTC')::date - %s::int
            GROUP BY app ORDER BY 3 DESC, app
            """,
            (user_id, days))
        apps = list(cur.fetchall())
    return {"days": days, "computers": computers, "runs": sum(a["runs"] for a in apps),
            "tokens_saved": sum(a["tokens_saved"] for a in apps), "by_app": apps}


def delete_all(user_id: str) -> None:
    with connection() as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM shared_codes WHERE user_id = %s", (user_id,))
        cur.execute("DELETE FROM shared_computers WHERE user_id = %s", (user_id,))
