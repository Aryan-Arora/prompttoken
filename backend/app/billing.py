"""Plans, checkout and subscription webhooks.

The owner picks a payment provider with environment variables (nothing is switched on until they
are set):

  Dodo Payments   DODO_PAYMENTS_API_KEY, DODO_PAYMENTS_WEBHOOK_KEY, DODO_PRODUCT_PRO (dollars) and
                  DODO_PRODUCT_PRO_INR (rupees, with UPI). A "merchant of record" that accepts
                  sellers in India. Uses Dodo's test mode unless DODO_PAYMENTS_ENVIRONMENT=live_mode
  Stripe          STRIPE_SECRET_KEY, STRIPE_WEBHOOK_SECRET, STRIPE_PRICE_PRO
  Lemon Squeezy   LEMONSQUEEZY_API_KEY, LEMONSQUEEZY_WEBHOOK_SECRET, LEMONSQUEEZY_STORE_ID,
                  LEMONSQUEEZY_VARIANT_PRO
                  (a "merchant of record": it charges sales tax and VAT and pays out to an individual,
                  which Stripe leaves to you)
  Several set     TOKSNIP_BILLING_PROVIDER=dodo|stripe|lemonsqueezy decides.
  Razorpay        RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET, RAZORPAY_WEBHOOK_SECRET, RAZORPAY_PLAN_PRO
                  (Indian rupees, with UPI Autopay, cards and netbanking; offered to visitors who
                  pick rupees, next to the dollar provider above)
  Team plan       DODO_PRODUCT_TEAM, DODO_PRODUCT_TEAM_INR / STRIPE_PRICE_TEAM /
                  LEMONSQUEEZY_VARIANT_TEAM / RAZORPAY_PLAN_TEAM. A plan is offered only where its
                  price id is set.

Card details never reach Toksnip: checkout happens on the provider's page, and the provider tells us
what changed through a signed webhook. A webhook is applied once even if it is delivered twice.

Plans (allowances and labels can be changed without code):
  free  TOKSNIP_FREE_MONTHLY_TOKENS (2,000,000 input tokens a month through the API)
  pro   TOKSNIP_PRO_MONTHLY_TOKENS (50,000,000), shown as TOKSNIP_PRO_PRICE_LABEL ("$12 a month")
        or TOKSNIP_PRO_PRICE_LABEL_INR ("₹499 a month")
  team  TOKSNIP_TEAM_MONTHLY_TOKENS (250,000,000) shared by up to TOKSNIP_TEAM_SEATS (5) people,
        shown as TOKSNIP_TEAM_PRICE_LABEL ("$39 a month") or TOKSNIP_TEAM_PRICE_LABEL_INR ("₹2,999 a month")
  The real price is whatever the price/variant/plan in the provider's dashboard charges.
"""
import base64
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

PAID_PLANS = ("pro", "team")
CURRENCIES = ("usd", "inr")
# Statuses that keep a paid plan. past_due: the provider is still retrying the card and will send a
# final status if it gives up. canceling: cancelled, but paid until the end of the period.
KEEPS_ACCESS = {"active", "trialing", "past_due", "canceling"}
# on_hold: no paid access, but the subscription still exists and charges again once the payment
# method is fixed, so a second one must not be started next to it.
STILL_BILLS = {"active", "trialing", "past_due", "on_hold"}
GRACE = timedelta(days=3)  # a renewal webhook can arrive a little after the period ends


def _int_env(name, default):
    try:
        return max(0, int(os.getenv(name, default)))
    except ValueError:
        return default


def plans() -> dict:
    return {
        "free": {"name": "Free", "price_label": "Free", "price_label_inr": "Free", "seats": 1,
                 "monthly_tokens": _int_env("TOKSNIP_FREE_MONTHLY_TOKENS", 2_000_000)},
        "pro": {"name": "Pro", "price_label": os.getenv("TOKSNIP_PRO_PRICE_LABEL", "$12 a month"),
                "price_label_inr": os.getenv("TOKSNIP_PRO_PRICE_LABEL_INR", "₹499 a month"), "seats": 1,
                "monthly_tokens": _int_env("TOKSNIP_PRO_MONTHLY_TOKENS", 50_000_000)},
        "team": {"name": "Team", "price_label": os.getenv("TOKSNIP_TEAM_PRICE_LABEL", "$39 a month"),
                 "price_label_inr": os.getenv("TOKSNIP_TEAM_PRICE_LABEL_INR", "₹2,999 a month"),
                 "seats": max(2, _int_env("TOKSNIP_TEAM_SEATS", 5)),
                 "monthly_tokens": _int_env("TOKSNIP_TEAM_MONTHLY_TOKENS", 250_000_000)},
    }


PRICE_ENV = {  # provider -> plan -> environment variable holding the provider's price/variant/plan id
    "stripe": {"pro": "STRIPE_PRICE_PRO", "team": "STRIPE_PRICE_TEAM"},
    "lemonsqueezy": {"pro": "LEMONSQUEEZY_VARIANT_PRO", "team": "LEMONSQUEEZY_VARIANT_TEAM"},
    "razorpay": {"pro": "RAZORPAY_PLAN_PRO", "team": "RAZORPAY_PLAN_TEAM"},
    "dodo": {"pro": "DODO_PRODUCT_PRO", "team": "DODO_PRODUCT_TEAM"},
}
# Dodo sells in both currencies, with one product for each.
PRICE_ENV_INR = {"dodo": {"pro": "DODO_PRODUCT_PRO_INR", "team": "DODO_PRODUCT_TEAM_INR"}}


def price_id(provider_name, plan, currency="usd"):
    names = PRICE_ENV_INR if currency == "inr" and provider_name in PRICE_ENV_INR else PRICE_ENV
    return os.getenv(names.get(provider_name, {}).get(plan, ""), "") or None


def plan_for_price(provider_name, value) -> str:
    """Which plan a provider's price/variant/plan id belongs to (free if none)."""
    value = str(value or "")
    for names in (PRICE_ENV, PRICE_ENV_INR):
        for plan, env in names.get(provider_name, {}).items():
            if value and value == os.getenv(env, ""):
                return plan
    return "free"


def _dodo_ready(product_env) -> bool:
    # Without the webhook key a customer could pay and never receive the plan.
    return all(os.getenv(k) for k in ("DODO_PAYMENTS_API_KEY", "DODO_PAYMENTS_WEBHOOK_KEY", product_env))


def inr_provider() -> str | None:
    razorpay = all(os.getenv(k) for k in ("RAZORPAY_KEY_ID", "RAZORPAY_KEY_SECRET", "RAZORPAY_PLAN_PRO"))
    dodo = _dodo_ready("DODO_PRODUCT_PRO_INR")
    if dodo and os.getenv("TOKSNIP_BILLING_PROVIDER", "").lower() == "dodo":
        return "dodo"
    return "razorpay" if razorpay else "dodo" if dodo else None


def provider_for(currency) -> str | None:
    return inr_provider() if currency == "inr" else provider()


def offered(currency) -> list:
    """Paid plans that can be bought in a currency right now."""
    name = provider_for(currency)
    return [plan for plan in PAID_PLANS if name and price_id(name, plan, currency)]


def provider() -> str | None:
    stripe = bool(os.getenv("STRIPE_SECRET_KEY") and os.getenv("STRIPE_PRICE_PRO"))
    lemon = bool(os.getenv("LEMONSQUEEZY_API_KEY") and os.getenv("LEMONSQUEEZY_STORE_ID")
                 and os.getenv("LEMONSQUEEZY_VARIANT_PRO"))
    dodo = _dodo_ready("DODO_PRODUCT_PRO")
    chosen = os.getenv("TOKSNIP_BILLING_PROVIDER", "").lower()
    if chosen == "dodo" and dodo:
        return "dodo"
    if chosen == "stripe" and stripe:
        return "stripe"
    if chosen == "lemonsqueezy" and lemon:
        return "lemonsqueezy"
    return "stripe" if stripe else "lemonsqueezy" if lemon else "dodo" if dodo else None


def public_plans() -> dict:
    currencies = {c: offered(c) for c in CURRENCIES}
    return {"billing_enabled": any(currencies.values()),
            "currencies": currencies,
            "plans": [{"id": k, **v} for k, v in plans().items()]}


def site_url() -> str:
    return os.getenv("TOKSNIP_SITE_URL", "https://toksnip.com").rstrip("/")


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
    own = effective_plan(row)
    team = team_of(user_id)
    plan = team["plan"] if team and own == "free" else own
    end = row.get("current_period_end") if row else None
    return {
        "plan": plan,
        "own_plan": own,
        "team_owner": team["owner_id"] if team and team["owner_id"] != user_id else None,
        "status": row["status"] if row else "none",
        "provider": row.get("provider") if row else None,
        "current_period_end": end.isoformat() if end else None,
        "renews": bool(row and row["status"] in ("active", "trialing")),
        "can_manage": bool(row and (row.get("customer_id") or row.get("provider") == "razorpay")
                           and row.get("subscription_id")),
        "can_cancel_here": bool(row and row.get("provider") == "razorpay" and own != "free"
                                and row["status"] in ("active", "past_due")),
        "monthly_tokens": plans()[plan]["monthly_tokens"],
    }


def team_of(user_id):
    """The team this account uses, if any: {"owner_id", "plan", "members"} while the owner's Team plan
    is in force. Owners are part of their own team."""
    try:
        with _connection() as conn, conn.cursor() as cur:
            cur.execute("SELECT owner_id FROM team_members WHERE member_id = %s", (user_id,))
            found = cur.fetchone()
            owner = found["owner_id"] if found else user_id
            cur.execute("SELECT * FROM subscriptions WHERE user_id = %s", (owner,))
            owner_row = cur.fetchone()
            if effective_plan(owner_row) != "team":
                return None
            cur.execute("SELECT member_id FROM team_members WHERE owner_id = %s", (owner,))
            members = [r["member_id"] for r in cur.fetchall()]
    except HTTPException:
        return None
    except Exception:  # team tables not created yet
        return None
    return {"owner_id": owner, "plan": "team", "members": members}


def allowance_scope(user_id):
    """(monthly input tokens, the accounts whose API use counts against them)."""
    try:
        own = effective_plan(_row(user_id))
    except HTTPException:
        return plans()["free"]["monthly_tokens"], [user_id]
    team = team_of(user_id)
    if team and plans()["team"]["monthly_tokens"] >= plans()[own]["monthly_tokens"]:
        return plans()["team"]["monthly_tokens"], [team["owner_id"], *team["members"]]
    return plans()[own]["monthly_tokens"], [user_id]


def monthly_tokens(user_id) -> int:
    """The account's API allowance. If billing data cannot be read, the free allowance applies."""
    return allowance_scope(user_id)[0]


def has_paid_plan(user_id) -> bool:
    try:
        row = _row(user_id)
    except HTTPException:
        return False
    return bool(row) and row["plan"] in PAID_PLANS and row["status"] in STILL_BILLS and (
        row["status"] == "on_hold" or effective_plan(row) != "free")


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


def _razorpay(path, payload=None, method="POST"):
    token = base64.b64encode(f"{os.environ['RAZORPAY_KEY_ID']}:{os.environ['RAZORPAY_KEY_SECRET']}".encode()).decode()
    return _request(f"https://api.razorpay.com/v1/{path}",
                    data=json.dumps(payload).encode() if payload is not None else None, method=method,
                    headers={"Authorization": f"Basic {token}", "Content-Type": "application/json"})


def _dodo(path, payload=None, method="POST"):
    live = os.getenv("DODO_PAYMENTS_ENVIRONMENT", "test_mode").lower() == "live_mode"
    return _request(f"https://{'live' if live else 'test'}.dodopayments.com/{path}",
                    data=json.dumps(payload or {}).encode() if method == "POST" else None, method=method,
                    headers={"Authorization": f"Bearer {os.environ['DODO_PAYMENTS_API_KEY']}",
                             "Content-Type": "application/json", "User-Agent": "toksnip"})


def checkout_url(user_id, email, plan="pro", currency="usd") -> str:
    if plan not in PAID_PLANS or currency not in CURRENCIES:
        raise HTTPException(status_code=400, detail="Unknown plan.")
    name = provider_for(currency)
    if name is None or not price_id(name, plan, currency):
        raise HTTPException(status_code=503, detail="This plan is not open yet.")
    if has_paid_plan(user_id):
        raise HTTPException(status_code=409, detail="You are already on a paid plan. Use Manage billing.")
    success = f"{site_url()}/account?billing=success"
    if name == "razorpay":
        # A subscription with UPI Autopay, card or netbanking; Razorpay's hosted page collects it.
        reply = _razorpay("subscriptions", {
            "plan_id": price_id("razorpay", plan), "total_count": 120, "quantity": 1, "customer_notify": 1,
            "notes": {"user_id": user_id, "plan": plan},
        })
        _save(user_id, provider="razorpay", subscription_id=reply["id"], status="incomplete")
        return reply["short_url"]
    if name == "dodo":
        payload = {
            "product_cart": [{"product_id": price_id("dodo", plan, currency), "quantity": 1}],
            "metadata": {"user_id": user_id, "plan": plan},
            # Dodo adds the outcome to this address (status=active, status=failed, ...).
            "return_url": f"{site_url()}/account?billing=returned",
            "cancel_url": f"{site_url()}/account?billing=cancelled",
        }
        row = _row(user_id)
        if row and row.get("provider") == "dodo" and row.get("customer_id"):
            payload["customer"] = {"customer_id": row["customer_id"]}
        elif email:
            payload["customer"] = {"email": email}
        if currency == "inr":  # UPI is offered only for an Indian billing address
            payload["billing_address"] = {"country": "IN"}
        return _dodo("checkouts", payload)["checkout_url"]
    if name == "stripe":
        fields = {
            "mode": "subscription",
            "line_items[0][price]": price_id("stripe", plan),
            "line_items[0][quantity]": "1",
            "client_reference_id": user_id,
            "metadata[user_id]": user_id,
            "metadata[plan]": plan,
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
            "variant": {"data": {"type": "variants", "id": price_id("lemonsqueezy", plan)}},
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
    if row["provider"] == "dodo":
        customer = urllib.parse.quote(row["customer_id"], safe="")
        back = urllib.parse.urlencode({"return_url": f"{site_url()}/account"})
        return _dodo(f"customers/{customer}/customer-portal/session?{back}")["link"]
    if row["provider"] == "lemonsqueezy" and row.get("subscription_id"):
        # Lemon Squeezy's portal links are signed and expire, so ask for a fresh one each time.
        reply = _lemon(f"subscriptions/{row['subscription_id']}", method="GET")
        return reply["data"]["attributes"]["urls"]["customer_portal"]
    if row["provider"] == "razorpay" and row.get("subscription_id"):
        # Razorpay has no customer portal: the subscription's own page shows its payments, and
        # cancelling is a button on the Toksnip account page (cancel_subscription below).
        reply = _razorpay(f"subscriptions/{row['subscription_id']}", method="GET")
        if reply.get("short_url"):
            return reply["short_url"]
    if row.get("portal_url"):
        return row["portal_url"]
    raise HTTPException(status_code=404, detail="There is no billing account to manage yet.")


def cancel_subscription(user_id) -> dict:
    """Cancel at the end of the paid period (Razorpay; the other providers cancel in their portal)."""
    row = _row(user_id)
    if not row or row.get("provider") != "razorpay" or not row.get("subscription_id"):
        raise HTTPException(status_code=404, detail="Cancel your plan under Manage billing.")
    _razorpay(f"subscriptions/{row['subscription_id']}/cancel", {"cancel_at_cycle_end": 1})
    _save(user_id, status="canceling")
    return current(user_id)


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
        plan = (obj.get("metadata") or {}).get("plan") if (obj.get("metadata") or {}).get("plan") in PAID_PLANS else "pro"
        _save(user_id, provider="stripe", customer_id=obj.get("customer"),
              subscription_id=obj.get("subscription"), plan=plan, last_event_at=_ts(event.get("created")),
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
              plan=plan_for_price("stripe", price),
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
          plan=plan_for_price("lemonsqueezy", variant),
          portal_url=(attrs.get("urls") or {}).get("customer_portal"),
          last_event_at=_iso(attrs.get("updated_at")))
    return status


def verify_razorpay(body: bytes, header: str | None, secret: str) -> dict:
    """Razorpay signs the raw body with HMAC-SHA256 (hex) in X-Razorpay-Signature."""
    return verify_lemon(body, header, secret)


RAZORPAY_STATUS = {"active": "active", "authenticated": "incomplete", "created": "incomplete",
                   "pending": "past_due", "halted": "canceled", "cancelled": "canceled",
                   "completed": "canceled", "expired": "canceled", "paused": "canceled"}


def apply_razorpay(event) -> str:
    name = event.get("event", "")
    sub = ((event.get("payload") or {}).get("subscription") or {}).get("entity") or {}
    if not name.startswith("subscription.") or not sub.get("id"):
        return "ignored"
    user_id = (sub.get("notes") or {}).get("user_id") or _user_for_subscription("razorpay", sub.get("id"))
    if not user_id:
        return "ignored: unknown subscription"
    status = RAZORPAY_STATUS.get(sub.get("status"), "canceled")
    if status == "active":
        row = _row(user_id)  # cancelled at the end of the period here: still paid until then
        if row and row.get("status") == "canceling" and row.get("subscription_id") == sub["id"]:
            status = "canceling"
    _save(user_id, provider="razorpay", subscription_id=sub["id"],
          customer_id=sub.get("customer_id") or None, plan=plan_for_price("razorpay", sub.get("plan_id")),
          status=status, current_period_end=_ts(sub.get("current_end") or sub.get("end_at")),
          last_event_at=_ts(event.get("created_at")))
    return status


def verify_dodo(body: bytes, headers, secret: str, tolerance=300, now=None) -> dict:
    """Dodo follows Standard Webhooks: base64 HMAC-SHA256 of `{id}.{timestamp}.{body}`, with a
    base64 key after `whsec_`. Old timestamps are refused (replays)."""
    event_id, timestamp = headers.get("webhook-id") or "", headers.get("webhook-timestamp") or ""
    try:
        age = abs((now or time.time()) - int(timestamp))
        key = base64.b64decode(secret.removeprefix("whsec_"), validate=True)
    except ValueError as exc:
        raise BadSignature("bad timestamp or key") from exc
    if not event_id or age > tolerance:
        raise BadSignature("no id, or timestamp too old")
    expected = base64.b64encode(
        hmac.new(key, f"{event_id}.{timestamp}.".encode() + body, hashlib.sha256).digest())
    signatures = [s[3:].encode() for s in (headers.get("webhook-signature") or "").split() if s.startswith("v1,")]
    if not any(hmac.compare_digest(expected, s) for s in signatures):
        raise BadSignature("signature mismatch")
    return json.loads(body)


# on_hold: a renewal failed and Dodo has paused access; it becomes active again once paid.
DODO_STATUS = {"pending": "incomplete", "active": "active", "past_due": "past_due", "on_hold": "on_hold",
               "paused": "on_hold", "cancelled": "canceled", "failed": "canceled", "expired": "canceled"}


def apply_dodo(event) -> str:
    sub, user_id = event.get("data") or {}, None
    kind, sub_id = str(event.get("type", "")), sub.get("subscription_id")
    if not sub_id:
        return "ignored"
    if kind == "payment.succeeded":
        # Dodo documents checkout metadata as reaching the payment, and does not say whether it also
        # reaches the subscription. So a first payment links the subscription to its account.
        user_id = (sub.get("metadata") or {}).get("user_id")
        if not user_id or _user_for_subscription("dodo", sub_id):
            return "ignored"
        sub = _dodo(f"subscriptions/{urllib.parse.quote(sub_id, safe='')}", method="GET")
    elif not kind.startswith("subscription."):
        return "ignored"
    user_id = user_id or (sub.get("metadata") or {}).get("user_id") or _user_for_subscription("dodo", sub_id)
    if not user_id:
        return "ignored: unknown subscription"
    status = DODO_STATUS.get(sub.get("status"), "canceled")
    if sub.get("status") in ("active", "cancelled") and sub.get("cancel_at_next_billing_date"):
        status = "canceling"  # paid until next_billing_date
    if status in ("canceled", "incomplete"):
        # An abandoned checkout, or an old subscription ending after a new one was bought, must not
        # take away the plan the account has now.
        row = _row(user_id)
        if row and row.get("subscription_id") not in (None, sub_id) and (
                effective_plan(row) != "free" or row["status"] == "on_hold"):
            return "ignored: another subscription is in force"
    _save(user_id, provider="dodo", subscription_id=sub_id,
          customer_id=(sub.get("customer") or {}).get("customer_id"),
          plan=plan_for_price("dodo", sub.get("product_id")), status=status,
          current_period_end=_iso(sub.get("next_billing_date")), last_event_at=_iso(event.get("timestamp")))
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
    elif provider_name == "razorpay":
        secret = os.getenv("RAZORPAY_WEBHOOK_SECRET")
        if not secret:
            raise HTTPException(status_code=503, detail="Webhook not configured.")
        try:
            event = verify_razorpay(body, headers.get("x-razorpay-signature"), secret)
        except (BadSignature, ValueError) as exc:
            raise HTTPException(status_code=400, detail="Bad signature.") from exc
        entity = ((event.get("payload") or {}).get("subscription") or {}).get("entity") or {}
        event_id = headers.get("x-razorpay-event-id") or ":".join(
            str(x) for x in (event.get("event"), entity.get("id"), event.get("created_at")))
        apply = apply_razorpay
    elif provider_name == "dodo":
        secret = os.getenv("DODO_PAYMENTS_WEBHOOK_KEY")
        if not secret:
            raise HTTPException(status_code=503, detail="Webhook not configured.")
        try:
            event = verify_dodo(body, headers, secret)
        except (BadSignature, ValueError) as exc:
            raise HTTPException(status_code=400, detail="Bad signature.") from exc
        event_id, apply = headers.get("webhook-id", ""), apply_dodo
    else:
        raise HTTPException(status_code=404, detail="Unknown provider.")
    if not event_id or _seen(provider_name, event_id):
        return {"received": True, "applied": "duplicate"}
    outcome = apply(event)  # if this fails the provider gets an error and retries; nothing is marked
    _mark_applied(provider_name, event_id)
    return {"received": True, "applied": outcome}
