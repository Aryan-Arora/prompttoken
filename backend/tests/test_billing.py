import hashlib
import hmac
import json
import os
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient

from app import billing
from app.auth import get_current_user
from app.limits import reset_rate_limits
from app.main import app

MIGRATIONS = sorted((Path(__file__).parents[1] / "migrations").glob("*.sql"))
STRIPE_SECRET, LEMON_SECRET = "whsec_test_secret", "lemon_test_secret"


def stripe_sig(body: bytes, secret=STRIPE_SECRET, t=None):
    t = int(t or time.time())
    return f"t={t},v1=" + hmac.new(secret.encode(), f"{t}.".encode() + body, hashlib.sha256).hexdigest()


def lemon_sig(body: bytes, secret=LEMON_SECRET):
    return hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


# --- No database needed ---------------------------------------------------------------------------

def test_stripe_signature_checks():
    body = b'{"id":"evt_1"}'
    assert billing.verify_stripe(body, stripe_sig(body), STRIPE_SECRET) == {"id": "evt_1"}
    with pytest.raises(billing.BadSignature):
        billing.verify_stripe(body, stripe_sig(body, "wrong"), STRIPE_SECRET)
    with pytest.raises(billing.BadSignature):
        billing.verify_stripe(body, stripe_sig(body, t=time.time() - 3600), STRIPE_SECRET)  # replay
    with pytest.raises(billing.BadSignature):
        billing.verify_stripe(b'{"id":"evt_2"}', stripe_sig(body), STRIPE_SECRET)  # body changed
    with pytest.raises(billing.BadSignature):
        billing.verify_stripe(body, None, STRIPE_SECRET)


def test_lemon_signature_checks():
    body = b'{"meta":{}}'
    assert billing.verify_lemon(body, lemon_sig(body), LEMON_SECRET) == {"meta": {}}
    with pytest.raises(billing.BadSignature):
        billing.verify_lemon(body, lemon_sig(body, "wrong"), LEMON_SECRET)
    with pytest.raises(billing.BadSignature):
        billing.verify_lemon(body, "", LEMON_SECRET)


def test_effective_plan():
    now = datetime.now(timezone.utc)
    row = lambda status, end=None, plan="pro": {"plan": plan, "status": status, "current_period_end": end}
    assert billing.effective_plan(None) == "free"
    assert billing.effective_plan(row("active", now + timedelta(days=20))) == "pro"
    assert billing.effective_plan(row("canceling", now + timedelta(days=2))) == "pro"
    assert billing.effective_plan(row("canceling", now - timedelta(days=10))) == "free"
    assert billing.effective_plan(row("active", now - timedelta(days=1))) == "pro"  # grace
    assert billing.effective_plan(row("canceled", now + timedelta(days=20))) == "free"
    assert billing.effective_plan(row("incomplete")) == "free"
    assert billing.effective_plan(row("active", plan="free")) == "free"


def test_provider_choice(monkeypatch):
    for name in ("STRIPE_SECRET_KEY", "STRIPE_PRICE_PRO", "LEMONSQUEEZY_API_KEY", "LEMONSQUEEZY_STORE_ID",
                 "LEMONSQUEEZY_VARIANT_PRO", "TOKSNIP_BILLING_PROVIDER"):
        monkeypatch.delenv(name, raising=False)
    assert billing.provider() is None and billing.public_plans()["billing_enabled"] is False
    monkeypatch.setenv("LEMONSQUEEZY_API_KEY", "k")
    monkeypatch.setenv("LEMONSQUEEZY_STORE_ID", "1")
    monkeypatch.setenv("LEMONSQUEEZY_VARIANT_PRO", "2")
    assert billing.provider() == "lemonsqueezy"
    monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_test_x")
    monkeypatch.setenv("STRIPE_PRICE_PRO", "price_1")
    assert billing.provider() == "stripe"
    monkeypatch.setenv("TOKSNIP_BILLING_PROVIDER", "lemonsqueezy")
    assert billing.provider() == "lemonsqueezy"


def test_plans_are_public_and_checkout_is_closed_without_a_provider(monkeypatch):
    for name in ("STRIPE_SECRET_KEY", "LEMONSQUEEZY_API_KEY", "RAZORPAY_KEY_ID"):
        monkeypatch.delenv(name, raising=False)
    client = TestClient(app)
    plans = client.get("/billing/plans").json()
    assert [p["id"] for p in plans["plans"]] == ["free", "pro", "team"] and not plans["billing_enabled"]
    assert plans["currencies"] == {"usd": [], "inr": []}
    assert client.post("/billing/webhook/stripe", content=b"{}").status_code in (400, 503)
    assert client.post("/billing/webhook/nope", content=b"{}").status_code == 404


# --- With a disposable Postgres -------------------------------------------------------------------

needs_db = pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="needs TEST_DATABASE_URL")


@pytest.fixture
def db(monkeypatch):
    url = os.environ["TEST_DATABASE_URL"]
    with psycopg.connect(url, autocommit=True) as conn:
        for path in MIGRATIONS:
            sql = path.read_text()
            if conn.info.server_version >= 130000:
                sql = sql.replace("CREATE EXTENSION IF NOT EXISTS pgcrypto;", "")
            conn.execute(sql, prepare=False)
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_test_x")
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", STRIPE_SECRET)
    monkeypatch.setenv("STRIPE_PRICE_PRO", "price_pro")
    monkeypatch.setenv("LEMONSQUEEZY_WEBHOOK_SECRET", LEMON_SECRET)
    monkeypatch.setenv("LEMONSQUEEZY_VARIANT_PRO", "77")
    monkeypatch.delenv("TOKSNIP_BILLING_PROVIDER", raising=False)
    reset_rate_limits()
    yield url
    app.dependency_overrides.clear()


def as_user(user_id, email=None):
    app.dependency_overrides[get_current_user] = lambda: {"sub": user_id, "email": email}


def post_stripe(client, event):
    body = json.dumps(event).encode()
    return client.post("/billing/webhook/stripe", content=body, headers={"stripe-signature": stripe_sig(body)})


def post_lemon(client, event):
    body = json.dumps(event).encode()
    return client.post("/billing/webhook/lemonsqueezy", content=body, headers={"x-signature": lemon_sig(body)})


@needs_db
def test_stripe_checkout_subscription_lifecycle(db, monkeypatch):
    client = TestClient(app)
    user = f"user-{uuid.uuid4()}"
    as_user(user, "a@example.com")
    calls = []

    def fake_request(url, *, data=None, headers=None, method="POST"):
        calls.append((url, data))
        return {"url": "https://checkout.stripe.test/session"}

    monkeypatch.setattr(billing, "_request", fake_request)
    assert client.get("/account/billing").json()["plan"] == "free"
    reply = client.post("/account/billing/checkout", json={"plan": "pro"})
    assert reply.status_code == 200 and reply.json()["url"].startswith("https://checkout.stripe.test")
    sent = calls[0][1].decode()
    assert "client_reference_id=" + user in sent and "customer_email=a%40example.com" in sent
    assert "subscription_data%5Bmetadata%5D%5Buser_id%5D=" + user in sent

    now = int(time.time())
    sub = {"id": "sub_1", "customer": "cus_1", "status": "active", "cancel_at_period_end": False,
           "metadata": {"user_id": user},
           "items": {"data": [{"price": {"id": "price_pro"}, "current_period_end": now + 30 * 86400}]}}
    done = {"id": "evt_a", "type": "checkout.session.completed", "created": now,
            "data": {"object": {"mode": "subscription", "client_reference_id": user, "customer": "cus_1",
                                "subscription": "sub_1", "payment_status": "paid"}}}
    assert post_stripe(client, done).json()["applied"] == "checkout"
    assert post_stripe(client, done).json()["applied"] == "duplicate"
    created = {"id": "evt_b", "type": "customer.subscription.created", "created": now + 1, "data": {"object": sub}}
    assert post_stripe(client, created).json()["applied"] == "active"
    state = client.get("/account/billing").json()
    assert state["plan"] == "pro" and state["monthly_tokens"] == 50_000_000 and state["can_manage"]

    # a paid account cannot be deleted while the plan renews; a second checkout is refused
    assert client.delete("/account").status_code == 409
    assert client.post("/account/billing/checkout", json={"plan": "pro"}).status_code == 409

    canceling = {**sub, "cancel_at_period_end": True}
    post_stripe(client, {"id": "evt_c", "type": "customer.subscription.updated", "created": now + 2,
                         "data": {"object": canceling}})
    assert client.get("/account/billing").json()["status"] == "canceling"
    assert client.get("/account/billing").json()["plan"] == "pro"

    # an older event arriving late does not roll the state back
    post_stripe(client, {"id": "evt_old", "type": "customer.subscription.updated", "created": now - 100,
                         "data": {"object": sub}})
    assert client.get("/account/billing").json()["status"] == "canceling"

    post_stripe(client, {"id": "evt_d", "type": "customer.subscription.deleted", "created": now + 3,
                         "data": {"object": {**sub, "status": "canceled"}}})
    state = client.get("/account/billing").json()
    assert state["plan"] == "free" and state["monthly_tokens"] == 2_000_000

    bad = json.dumps(done).encode()
    assert client.post("/billing/webhook/stripe", content=bad,
                       headers={"stripe-signature": stripe_sig(bad, "forged")}).status_code == 400

    portal = client.post("/account/billing/portal")
    assert portal.status_code == 200 and "billing_portal/sessions" in calls[-1][0]
    assert client.delete("/account").status_code in (204, 503)


@needs_db
def test_lemon_subscription_lifecycle_and_api_allowance(db, monkeypatch):
    client = TestClient(app)
    user = f"user-{uuid.uuid4()}"
    as_user(user)
    renews = (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()

    def event(name, status, updated, ends=None):
        return {"meta": {"event_name": name, "custom_data": {"user_id": user}},
                "data": {"type": "subscriptions", "id": "991",
                         "attributes": {"status": status, "variant_id": 77, "customer_id": 5,
                                        "renews_at": renews, "ends_at": ends, "updated_at": updated,
                                        "urls": {"customer_portal": "https://lemon.test/portal"}}}}

    assert post_lemon(client, event("subscription_created", "active", "2026-12-12T00:00:00Z")).json()["applied"] == "active"
    assert billing.monthly_tokens(user) == 50_000_000
    soon = (datetime.now(timezone.utc) + timedelta(days=5)).isoformat()
    post_lemon(client, event("subscription_cancelled", "cancelled", "2026-12-12T01:00:00Z", ends=soon))
    state = client.get("/account/billing").json()
    assert state["status"] == "canceling" and state["plan"] == "pro"
    assert client.delete("/account").status_code != 409  # already cancelled: deletion allowed
    past = (datetime.now(timezone.utc) - timedelta(days=10)).isoformat()
    post_lemon(client, event("subscription_expired", "expired", "2026-12-12T02:00:00Z", ends=past))
    assert billing.monthly_tokens(user) == 2_000_000
    body = json.dumps(event("subscription_created", "active", "x")).encode()
    assert client.post("/billing/webhook/lemonsqueezy", content=body,
                       headers={"x-signature": "0" * 64}).status_code == 400
