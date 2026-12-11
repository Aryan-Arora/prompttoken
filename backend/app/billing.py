"""Plans, checkout and subscription webhooks.

Two payment providers are supported; the owner picks one with environment variables (nothing is
switched on until they are set):

  Stripe          STRIPE_SECRET_KEY, STRIPE_WEBHOOK_SECRET, STRIPE_PRICE_PRO
  Lemon Squeezy   LEMONSQUEEZY_API_KEY, LEMONSQUEEZY_WEBHOOK_SECRET, LEMONSQUEEZY_STORE_ID,
                  LEMONSQUEEZY_VARIANT_PRO
                  (a "merchant of record": it charges sales tax and VAT and pays out to an individual,
                  which Stripe leaves to you)
  Both set        TOKSNIP_BILLING_PROVIDER=stripe|lemonsqueezy decides.

Card details never reach Toksnip: checkout happens on the provider's page, and the provider tells us
what changed through a signed webhook. A webhook is applied once even if it is delivered twice.

Plans (allowances and labels can be changed without code):
  free  TOKSNIP_FREE_MONTHLY_TOKENS (2,000,000 input tokens a month through the API)
  pro   TOKSNIP_PRO_MONTHLY_TOKENS (50,000,000), shown as TOKSNIP_PRO_PRICE_LABEL ("$9 a month");
        the real price is whatever the price/variant in the provider's dashboard charges.
"""
import hashlib
import hmac
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException

PAID_PLANS = ("pro",)
# Statuses that keep a paid plan. past_due: the provider is still retrying the card and will send a
# final status if it gives up. canceling: cancelled, but paid until the end of the period.
KEEPS_ACCESS = {"active", "trialing", "past_due", "canceling"}
GRACE = timedelta(days=3)  # a renewal webhook can arrive a little after the period ends


def _int_env(name, default):
    try:
        return max(0, int(os.getenv(name, default)))
    except ValueError:
        return default


def plans() -> dict:
    return {
        "free": {"name": "Free", "price_label": "Free",
                 "monthly_tokens": _int_env("TOKSNIP_FREE_MONTHLY_TOKENS", 2_000_000)},
        "pro": {"name": "Pro", "price_label": os.getenv("TOKSNIP_PRO_PRICE_LABEL", "$9 a month"),
                "monthly_tokens": _int_env("TOKSNIP_PRO_MONTHLY_TOKENS", 50_000_000)},
    }


def provider() -> str | None:
    stripe = bool(os.getenv("STRIPE_SECRET_KEY") and os.getenv("STRIPE_PRICE_PRO"))
    lemon = bool(os.getenv("LEMONSQUEEZY_API_KEY") and os.getenv("LEMONSQUEEZY_STORE_ID")
                 and os.getenv("LEMONSQUEEZY_VARIANT_PRO"))
    chosen = os.getenv("TOKSNIP_BILLING_PROVIDER", "").lower()
    if chosen == "stripe" and stripe:
        return "stripe"
    if chosen == "lemonsqueezy" and lemon:
        return "lemonsqueezy"
    return "stripe" if stripe else "lemonsqueezy" if lemon else None


def public_plans() -> dict:
    return {"billing_enabled": provider() is not None,
            "plans": [{"id": k, **v} for k, v in plans().items()]}


def site_url() -> str:
    return os.getenv("TOKSNIP_SITE_URL", "https://toksnip.vercel.app").rstrip("/")


# --- Stored state ---------------------------------------------------------------------------------

def _connection():
    from .saved_runs import connection

    return connection()


def _row(user_id):
    with _connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT * FROM subscriptions WHERE user_id = %s", (user_id,))
        return cur.fetchone()


def effective_plan(row, now=None) -> str:
    """The plan the account gets right now, from its stored subscription row (or None)."""
    if not row or row["plan"] not in PAID_PLANS or row["status"] not in KEEPS_ACCESS:
        return "free"
    end = row.get("current_period_end")
    now = now or datetime.now(timezone.utc)
    if end is not None and end + GRACE < now:
        return "free"
    return row["plan"]


def current(user_id) -> dict:
    row = _row(user_id)
    plan = effective_plan(row)
    end = row.get("current_period_end") if row else None
    return {
        "plan": plan,
        "status": row["status"] if row else "none",
        "provider": row.get("provider") if row else None,
        "current_period_end": end.isoformat() if end else None,
        "renews": bool(row and row["status"] in ("active", "trialing")),
        "can_manage": bool(row and row.get("customer_id")),
        "monthly_tokens": plans()[plan]["monthly_tokens"],
    }


def monthly_tokens(user_id) -> int:
    """The account's API allowance. If billing data cannot be read, the free allowance applies."""
    try:
        return plans()[effective_plan(_row(user_id))]["monthly_tokens"]
    except HTTPException:
        return plans()["free"]["monthly_tokens"]


def has_paid_plan(user_id) -> bool:
    try:
        row = _row(user_id)
    except HTTPException:
        return False
    return effective_plan(row) != "free" and row["status"] != "canceling"


def delete(user_id) -> None:
    with _connection() as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM subscriptions WHERE user_id = %s", (user_id,))


_COLUMNS = {"plan", "status", "provider", "customer_id", "subscription_id", "current_period_end",
            "portal_url", "last_event_at"}


def _save(user_id, **fields):
    """Upsert the account's row. An event older than the newest one already applied changes nothing,
    because providers do not promise to deliver events in order."""
    fields = {k: v for k, v in fields.items() if v is not None}
    assert set(fields) <= _COLUMNS, fields
    columns = ["user_id", *fields]
    updates = ", ".join(f"{c} = EXCLUDED.{c}" for c in fields) or "user_id = EXCLUDED.user_id"
    with _connection() as conn, conn.cursor() as cur:
        cur.execute(
            f"INSERT INTO subscriptions ({', '.join(columns)}, updated_at) "
            f"VALUES ({', '.join(['%s'] * len(columns))}, now()) "
            f"ON CONFLICT (user_id) DO UPDATE SET {updates}, updated_at = now() "
            "WHERE subscriptions.last_event_at IS NULL OR EXCLUDED.last_event_at IS NULL "
            "OR EXCLUDED.last_event_at >= subscriptions.last_event_at",
            (user_id, *fields.values()),
        )


def _user_for_subscription(provider_name, subscription_id):
    with _connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT user_id FROM subscriptions WHERE provider = %s AND subscription_id = %s",
                    (provider_name, subscription_id))
        row = cur.fetchone()
    return row["user_id"] if row else None


def _seen(provider_name, event_id) -> bool:
    with _connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT 1 FROM billing_events WHERE provider = %s AND event_id = %s", (provider_name, event_id))
        return cur.fetchone() is not None


def _mark_applied(provider_name, event_id) -> None:
    with _connection() as conn, conn.cursor() as cur:
        cur.execute("INSERT INTO billing_events (provider, event_id) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                    (provider_name, event_id))


# --- Provider calls -------------------------------------------------------------------------------

def _request(url, *, data=None, headers=None, method="POST"):
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as exc:
        detail = exc.read()[:500].decode("utf-8", "replace")
        raise HTTPException(status_code=502, detail="The payment provider refused the request.") from \
            RuntimeError(f"{exc.code}: {detail}")
    except (urllib.error.URLError, TimeoutError) as exc:
        raise HTTPException(status_code=502, detail="The payment provider could not be reached.") from exc


def _stripe(path, fields):
    body = urllib.parse.urlencode(fields).encode()
    return _request(f"https://api.stripe.com/v1/{path}", data=body, headers={
        "Authorization": f"Bearer {os.environ['STRIPE_SECRET_KEY']}",
        "Content-Type": "application/x-www-form-urlencoded",
    })


def _lemon(path, payload=None, method="POST"):
    return _request(f"https://api.lemonsqueezy.com/v1/{path}",
                    data=json.dumps(payload).encode() if payload is not None else None, method=method,
                    headers={"Authorization": f"Bearer {os.environ['LEMONSQUEEZY_API_KEY']}",
                             "Accept": "application/vnd.api+json",
                             "Content-Type": "application/vnd.api+json"})


def checkout_url(user_id, email, plan="pro") -> str:
    if plan not in PAID_PLANS:
        raise HTTPException(status_code=400, detail="Unknown plan.")
    name = provider()
    if name is None:
        raise HTTPException(status_code=503, detail="Paid plans are not open yet.")
    if has_paid_plan(user_id):
        raise HTTPException(status_code=409, detail="You are already on a paid plan. Use Manage billing.")
    success = f"{site_url()}/account?billing=success"
    if name == "stripe":
        fields = {
            "mode": "subscription",
            "line_items[0][price]": os.environ["STRIPE_PRICE_PRO"],
            "line_items[0][quantity]": "1",
            "client_reference_id": user_id,
            "metadata[user_id]": user_id,
            "subscription_data[metadata][user_id]": user_id,
            "success_url": success,
            "cancel_url": f"{site_url()}/account?billing=cancelled",
            "allow_promotion_codes": "true",
        }
        row = _row(user_id)
        if row and row.get("provider") == "stripe" and row.get("customer_id"):
            fields["customer"] = row["customer_id"]
        elif email:
            fields["customer_email"] = email
        return _stripe("checkout/sessions", fields)["url"]
    checkout_data = {"custom": {"user_id": user_id}}
    if email:
        checkout_data["email"] = email
    reply = _lemon("checkouts", {"data": {
        "type": "checkouts",
        "attributes": {"checkout_data": checkout_data, "product_options": {"redirect_url": success}},
        "relationships": {
            "store": {"data": {"type": "stores", "id": os.environ["LEMONSQUEEZY_STORE_ID"]}},
            "variant": {"data": {"type": "variants", "id": os.environ["LEMONSQUEEZY_VARIANT_PRO"]}},
        },
    }})
    return reply["data"]["attributes"]["url"]


def portal_url(user_id) -> str:
    row = _row(user_id)
    if not row or not row.get("customer_id"):
        raise HTTPException(status_code=404, detail="There is no billing account to manage yet.")
    if row["provider"] == "stripe":
        return _stripe("billing_portal/sessions", {"customer": row["customer_id"],
                                                   "return_url": f"{site_url()}/account"})["url"]
    if row["provider"] == "lemonsqueezy" and row.get("subscription_id"):
        # Lemon Squeezy's portal links are signed and expire, so ask for a fresh one each time.
        reply = _lemon(f"subscriptions/{row['subscription_id']}", method="GET")
        return reply["data"]["attributes"]["urls"]["customer_portal"]
    if row.get("portal_url"):
        return row["portal_url"]
    raise HTTPException(status_code=404, detail="There is no billing account to manage yet.")


# --- Webhooks -------------------------------------------------------------------------------------

class BadSignature(Exception):
    pass


def verify_stripe(body: bytes, header: str | None, secret: str, tolerance=300, now=None) -> dict:
    """Stripe signs `{timestamp}.{body}` with HMAC-SHA256; old timestamps are refused (replays)."""
    parts = dict(p.split("=", 1) for p in (header or "").split(",") if "=" in p)
    signatures = [p.split("=", 1)[1] for p in (header or "").split(",") if p.startswith("v1=")]
    try:
        timestamp = int(parts.get("t", ""))
    except ValueError as exc:
        raise BadSignature("no timestamp") from exc
    if abs((now or time.time()) - timestamp) > tolerance:
        raise BadSignature("timestamp too old")
    expected = hmac.new(secret.encode(), f"{timestamp}.".encode() + body, hashlib.sha256).hexdigest()
    if not any(hmac.compare_digest(expected, s) for s in signatures):
        raise BadSignature("signature mismatch")
    return json.loads(body)


def verify_lemon(body: bytes, header: str | None, secret: str) -> dict:
    expected = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    if not header or not hmac.compare_digest(expected, header):
        raise BadSignature("signature mismatch")
    return json.loads(body)


def _ts(seconds):
    return datetime.fromtimestamp(int(seconds), timezone.utc) if seconds else None


def _iso(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00")) if value else None


STRIPE_STATUS = {"active": "active", "trialing": "trialing", "past_due": "past_due",
                 "canceled": "canceled", "unpaid": "canceled", "incomplete": "incomplete",
                 "incomplete_expired": "canceled", "paused": "canceled"}
LEMON_STATUS = {"active": "active", "on_trial": "trialing", "past_due": "past_due",
                "cancelled": "canceling", "expired": "canceled", "unpaid": "canceled", "paused": "canceled"}


def apply_stripe(event) -> str:
    kind, obj = event.get("type"), event.get("data", {}).get("object", {})
    if kind == "checkout.session.completed" and obj.get("mode") == "subscription":
        user_id = obj.get("client_reference_id") or (obj.get("metadata") or {}).get("user_id")
        if not user_id:
            return "ignored: no account"
        _save(user_id, provider="stripe", customer_id=obj.get("customer"),
              subscription_id=obj.get("subscription"), plan="pro", last_event_at=_ts(event.get("created")),
              status="active" if obj.get("payment_status") in ("paid", "no_payment_required") else None)
        return "checkout"
    if kind in ("customer.subscription.created", "customer.subscription.updated",
                "customer.subscription.deleted"):
        user_id = (obj.get("metadata") or {}).get("user_id") or _user_for_subscription("stripe", obj.get("id"))
        if not user_id:
            return "ignored: unknown subscription"
        items = (obj.get("items") or {}).get("data") or [{}]
        price = (items[0].get("price") or {}).get("id")
        status = "canceled" if kind.endswith("deleted") else STRIPE_STATUS.get(obj.get("status"), "canceled")
        if status == "active" and obj.get("cancel_at_period_end"):
            status = "canceling"
        end = obj.get("current_period_end") or items[0].get("current_period_end")
        _save(user_id, provider="stripe", customer_id=obj.get("customer"), subscription_id=obj.get("id"),
              plan="pro" if price == os.getenv("STRIPE_PRICE_PRO") else "free",
              status=status, current_period_end=_ts(end), last_event_at=_ts(event.get("created")))
        return status
    return "ignored"


def apply_lemon(event) -> str:
    meta, data = event.get("meta", {}), event.get("data", {})
    name = meta.get("event_name", "")
    if not name.startswith("subscription_") or data.get("type") != "subscriptions":
        return "ignored"
    attrs = data.get("attributes", {})
    user_id = (meta.get("custom_data") or {}).get("user_id") or _user_for_subscription("lemonsqueezy", str(data.get("id")))
    if not user_id:
        return "ignored: unknown subscription"
    status = LEMON_STATUS.get(attrs.get("status"), "canceled")
    end = attrs.get("ends_at") if status in ("canceling", "canceled") else attrs.get("renews_at")
    variant = str(attrs.get("variant_id", ""))
    _save(user_id, provider="lemonsqueezy", customer_id=str(attrs.get("customer_id") or "") or None,
          subscription_id=str(data.get("id")), status=status, current_period_end=_iso(end),
          plan="pro" if variant == os.getenv("LEMONSQUEEZY_VARIANT_PRO") else "free",
          portal_url=(attrs.get("urls") or {}).get("customer_portal"),
          last_event_at=_iso(attrs.get("updated_at")))
    return status


def handle_webhook(provider_name, body: bytes, headers) -> dict:
    if provider_name == "stripe":
        secret = os.getenv("STRIPE_WEBHOOK_SECRET")
        if not secret:
            raise HTTPException(status_code=503, detail="Webhook not configured.")
        try:
            event = verify_stripe(body, headers.get("stripe-signature"), secret)
        except (BadSignature, ValueError) as exc:
            raise HTTPException(status_code=400, detail="Bad signature.") from exc
        event_id, apply = event.get("id", ""), apply_stripe
    elif provider_name == "lemonsqueezy":
        secret = os.getenv("LEMONSQUEEZY_WEBHOOK_SECRET")
        if not secret:
            raise HTTPException(status_code=503, detail="Webhook not configured.")
        try:
            event = verify_lemon(body, headers.get("x-signature"), secret)
        except (BadSignature, ValueError) as exc:
            raise HTTPException(status_code=400, detail="Bad signature.") from exc
        attrs = event.get("data", {}).get("attributes", {})
        event_id = ":".join(str(x) for x in (event.get("meta", {}).get("event_name"), event.get("data", {}).get("id"),
                                             attrs.get("updated_at")))
        apply = apply_lemon
    else:
        raise HTTPException(status_code=404, detail="Unknown provider.")
    if not event_id or _seen(provider_name, event_id):
        return {"received": True, "applied": "duplicate"}
    outcome = apply(event)  # if this fails the provider gets an error and retries; nothing is marked
    _mark_applied(provider_name, event_id)
    return {"received": True, "applied": outcome}
