"""Per-account preferences: the price used to turn saved tokens into money, and the weekly email.

The email address is copied from the sign-in session only when the weekly email is switched on, and
removed when it is switched off, so Toksnip keeps no address it does not need.
"""
import secrets
from decimal import Decimal

from fastapi import HTTPException

from . import pricing

DEFAULT_PRICE_MODEL = "gpt-5"


def _connection():
    from .saved_runs import connection

    return connection()


def default_price():
    found = pricing.price_for(DEFAULT_PRICE_MODEL)
    return found[0] if found else 1.25


def get(user_id) -> dict:
    with _connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT * FROM account_settings WHERE user_id = %s", (user_id,))
        row = cur.fetchone()
    return public(row)


def public(row) -> dict:
    row = row or {}
    per_million = row.get("price_per_million")
    model = row.get("price_model")
    if per_million is None:
        known = pricing.price_for(model) if model else None
        per_million = known[0] if known else default_price()
        model = model if known else DEFAULT_PRICE_MODEL
    return {
        "price_model": model,  # None means a custom price the user typed
        "price_per_million": float(per_million),
        "weekly_email": bool(row.get("weekly_email")),
        "email": row.get("email") if row.get("weekly_email") else None,
    }


def update(user_id, email, *, price_model=None, price_per_million=None, weekly_email=None):
    """Change the given fields. A known model sets its price; a typed price clears the model."""
    fields = {}
    if price_model is not None:
        known = pricing.price_for(price_model)
        if not known:
            raise HTTPException(status_code=400, detail="Unknown model. Type a price instead.")
        fields.update(price_model=price_model, price_per_million=Decimal(str(known[0])))
    elif price_per_million is not None:
        fields.update(price_model=None, price_per_million=Decimal(str(price_per_million)))
    if weekly_email is True:
        if not email:
            raise HTTPException(status_code=400, detail="Your account has no email address to send to.")
        fields.update(weekly_email=True, email=email)
    elif weekly_email is False:
        fields.update(weekly_email=False, email=None)
    if not fields:
        return get(user_id)
    columns = list(fields)
    with _connection() as conn, conn.cursor() as cur:
        cur.execute(
            f"INSERT INTO account_settings (user_id, unsubscribe_token, {', '.join(columns)}, updated_at) "
            f"VALUES (%s, %s, {', '.join(['%s'] * len(columns))}, now()) "
            f"ON CONFLICT (user_id) DO UPDATE SET "
            + ", ".join(f"{c} = EXCLUDED.{c}" for c in columns)
            + ", updated_at = now(), unsubscribe_token = coalesce(account_settings.unsubscribe_token, "
              "EXCLUDED.unsubscribe_token) RETURNING *",
            (user_id, secrets.token_urlsafe(24), *fields.values()),
        )
        return public(cur.fetchone())


def unsubscribe(token) -> bool:
    if not token or len(token) > 100:
        return False
    with _connection() as conn, conn.cursor() as cur:
        cur.execute("UPDATE account_settings SET weekly_email = false, email = NULL, updated_at = now() "
                    "WHERE unsubscribe_token = %s RETURNING user_id", (token,))
        return cur.fetchone() is not None


def delete(user_id) -> None:
    with _connection() as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM account_settings WHERE user_id = %s", (user_id,))
