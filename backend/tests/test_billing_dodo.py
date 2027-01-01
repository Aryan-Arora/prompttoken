"""Dodo Payments: dollar and rupee checkout, webhooks and the customer portal."""
import base64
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
KEY = base64.b64encode(b"dodo-test-webhook-key-32-bytes!!").decode()
SECRET = "whsec_" + KEY
ENV = {
    "DODO_PAYMENTS_API_KEY": "dodo_test_key", "DODO_PAYMENTS_WEBHOOK_KEY": SECRET,
    "DODO_PRODUCT_PRO": "pdt_pro", "DODO_PRODUCT_TEAM": "pdt_team",
}


@pytest.fixture(autouse=True)
def dodo_env(monkeypatch):
    for name in ("STRIPE_SECRET_KEY", "LEMONSQUEEZY_API_KEY", "RAZORPAY_KEY_ID", "TOKSNIP_BILLING_PROVIDER",
                 "DODO_PAYMENTS_ENVIRONMENT"):
        monkeypatch.delenv(name, raising=False)
    for name, value in ENV.items():
        monkeypatch.setenv(name, value)
    reset_rate_limits()
    yield
    app.dependency_overrides.clear()


def signed(body, event_id="evt_1", at=None, key=KEY):
    at = str(int(at or time.time()))
    digest = hmac.new(base64.b64decode(key), f"{event_id}.{at}.".encode() + body, hashlib.sha256).digest()
    return {"webhook-id": event_id, "webhook-timestamp": at,
            "webhook-signature": "v1,b2xk v1," + base64.b64encode(digest).decode()}


# --- No database needed ---------------------------------------------------------------------------

def test_signature_checks():
    # Published Standard Webhooks example, so this does not only agree with the helper above.
    body = b'{"test": 2432232314}'
    headers = {"webhook-id": "msg_p5jXN8AQM9LWM0D4loKWxJek", "webhook-timestamp": "1614265330",
               "webhook-signature": "v1,g0hM9SsE+OTPJTGt/tmIKtSyZlE3uFJELVlNIOLJ1OE="}
    known = "whsec_MfKQ9r8GKYqrTwjUPD8ILPZIo2LaLaSw"
    assert billing.verify_dodo(body, headers, known, now=1614265330) == {"test": 2432232314}
    for bad_body, bad_headers, secret, now in (
        (b'{"test": 1}', headers, known, 1614265330),            # body changed
        (body, headers, known, 1614265330 + 3600),               # replay
        (body, headers, SECRET, 1614265330),                     # other key
        (body, {**headers, "webhook-id": "msg_2"}, known, 1614265330),
        (body, {**headers, "webhook-signature": "v1,é"}, known, 1614265330),
        (body, {}, known, 1614265330),
        (body, headers, "whsec_not base64", 1614265330),
    ):
        with pytest.raises(billing.BadSignature):
            billing.verify_dodo(bad_body, bad_headers, secret, now=now)


def test_one_product_for_every_country(monkeypatch):
    assert billing.public_plans()["currencies"] == {"usd": ["pro", "team"], "inr": []}
    assert billing.plan_for_price("dodo", "pdt_team") == "team"
    assert billing.plan_for_price("dodo", "pdt_pro") == "pro"
    assert billing.plan_for_price("dodo", "other") == "free"
    monkeypatch.delenv("DODO_PAYMENTS_WEBHOOK_KEY")  # paid but never upgraded: keep it closed
    assert billing.public_plans()["billing_enabled"] is False


def test_default_prices():
    plans = billing.plans()
    assert plans["pro"]["price_label"] == "$12 a month" and plans["team"]["price_label"] == "$39 a month"
    assert plans["pro"]["price_label_inr"] == "₹499 a month" and plans["team"]["price_label_inr"] == "₹3,000 a month"


def test_plans_say_the_visitors_country_and_are_never_cached():
    client = TestClient(app)
    india = client.get("/billing/plans", headers={"X-Vercel-IP-Country": "IN"})
    assert india.json()["country"] == "IN"
    assert client.get("/billing/plans").json()["country"] is None
    assert india.headers["cache-control"] == "private, no-store"


# --- With a disposable Postgres -------------------------------------------------------------------

needs_db = pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="needs TEST_DATABASE_URL")


@pytest.fixture
def account(monkeypatch):
    url = os.environ["TEST_DATABASE_URL"]
    with psycopg.connect(url, autocommit=True) as conn:
        for path in MIGRATIONS:
            conn.execute(path.read_text().replace("CREATE EXTENSION IF NOT EXISTS pgcrypto;", ""), prepare=False)
    monkeypatch.setenv("DATABASE_URL", url)
    user = f"user-{uuid.uuid4()}"
    app.dependency_overrides[get_current_user] = lambda: {"sub": user, "email": "a@example.com"}
    return user


@pytest.fixture
def calls(monkeypatch):
    made = []

    def fake_request(url, *, data=None, headers=None, method="POST"):
        made.append((url, json.loads(data) if data else None))
        if method == "GET":
            return {"subscription_id": "sub_9", "product_id": "pdt_pro", "status": "active", "metadata": {},
                    "customer": {"customer_id": "cus_9"}, "cancel_at_next_billing_date": False,
                    "next_billing_date": (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()}
        return {"checkout_url": "https://test.checkout.dodopayments.com/s", "link": "https://portal.test/x"}

    monkeypatch.setattr(billing, "_request", fake_request)
    return made


def send(client, user, status, *, sub="sub_1", product="pdt_pro", at=0, end=30, kind="subscription.updated", **extra):
    now = datetime.now(timezone.utc)
    event = {"business_id": "bus_1", "type": kind,
             "timestamp": (now + timedelta(seconds=at)).isoformat().replace("+00:00", "Z"),
             "data": {"payload_type": "Subscription", "subscription_id": sub, "product_id": product,
                      "status": status, "customer": {"customer_id": "cus_1", "email": "a@example.com"},
                      "cancel_at_next_billing_date": False, "metadata": {"user_id": user} if user else {},
                      "next_billing_date": (now + timedelta(days=end)).isoformat(), **extra}}
    body = json.dumps(event).encode()
    headers = signed(body, f"evt_{uuid.uuid4()}")
    reply = client.post("/billing/webhook/dodo", content=body, headers=headers)
    assert reply.status_code == 200, reply.text
    assert client.post("/billing/webhook/dodo", content=body, headers=headers).json()["applied"] == "duplicate"
    return reply.json()["applied"]


@needs_db
def test_subscription_lifecycle(account, calls, monkeypatch):
    client = TestClient(app)
    checkout = client.post("/account/billing/checkout", json={"plan": "pro"})
    assert checkout.json()["url"] == "https://test.checkout.dodopayments.com/s"
    url, sent = calls[0]
    assert url == "https://test.dodopayments.com/checkouts"
    assert sent["product_cart"] == [{"product_id": "pdt_pro", "quantity": 1}]
    assert sent["metadata"] == {"user_id": account, "plan": "pro"} and sent["customer"] == {"email": "a@example.com"}
    assert "billing_address" not in sent and "billing_currency" not in sent  # country unknown: Dodo decides

    client.post("/account/billing/checkout", json={"plan": "team"})
    assert calls[1][1]["product_cart"][0]["product_id"] == "pdt_team"
    monkeypatch.setenv("DODO_PAYMENTS_ENVIRONMENT", "live_mode")
    client.post("/account/billing/checkout", json={"plan": "pro"})
    assert calls[2][0] == "https://live.dodopayments.com/checkouts"

    assert send(client, account, "pending") == "incomplete"
    assert client.get("/account/billing").json()["plan"] == "free"
    assert send(client, account, "active", at=1) == "active"
    state = client.get("/account/billing").json()
    assert state["plan"] == "pro" and state["monthly_tokens"] == 50_000_000 and state["can_manage"]
    assert client.post("/account/billing/checkout", json={"plan": "pro"}).status_code == 409
    assert client.delete("/account").status_code == 409

    assert client.post("/account/billing/portal").json()["url"] == "https://portal.test/x"
    assert "/customers/cus_1/customer-portal/session?return_url=" in calls[-1][0]

    # a later event without our metadata is matched by its subscription id
    assert send(client, None, "past_due", at=2) == "past_due"
    assert client.get("/account/billing").json()["plan"] == "pro"

    # on hold: no paid access, but a second subscription would charge twice after recovery
    assert send(client, account, "on_hold", at=3) == "on_hold"
    state = client.get("/account/billing").json()
    assert state["plan"] == "free" and state["status"] == "on_hold" and state["can_manage"]
    assert client.post("/account/billing/checkout", json={"plan": "pro"}).status_code == 409
    assert client.delete("/account").status_code == 409

    assert send(client, account, "active", at=4, cancel_at_next_billing_date=True) == "canceling"
    assert client.get("/account/billing").json()["plan"] == "pro"
    send(client, account, "active", at=-100)  # late and out of order
    assert client.get("/account/billing").json()["status"] == "canceling"
    # cancelled, but paid to the end of the period
    assert send(client, account, "cancelled", at=4.5, cancel_at_next_billing_date=True) == "canceling"
    assert client.get("/account/billing").json()["plan"] == "pro"
    assert send(client, account, "cancelled", at=5) == "canceled"
    assert client.get("/account/billing").json()["plan"] == "free"
    client.post("/account/billing/checkout", json={"plan": "pro"})  # buying again reuses the customer
    assert calls[-1][1]["customer"] == {"customer_id": "cus_1"}


@needs_db
@pytest.mark.parametrize("country, currency", [("IN", None), ("GB", "USD"), ("US", "USD")])
def test_checkout_is_in_dollars_outside_india(account, calls, country, currency):
    reply = TestClient(app).post("/account/billing/checkout", json={"plan": "pro"},
                                 headers={"x-vercel-ip-country": country})
    assert reply.status_code == 200
    assert calls[0][1].get("billing_currency") == currency


@needs_db
def test_first_payment_links_a_subscription_without_metadata(account, calls):
    client = TestClient(app)
    assert send(client, None, "active", sub="sub_9").startswith("ignored")
    assert client.get("/account/billing").json()["plan"] == "free"
    assert send(client, account, "succeeded", sub="sub_9", at=1, kind="payment.succeeded") == "active"
    assert calls == [("https://test.dodopayments.com/subscriptions/sub_9", None)]
    assert client.get("/account/billing").json()["plan"] == "pro"
    # renewals follow the stored link and need no further lookup
    assert send(client, account, "succeeded", sub="sub_9", at=2, kind="payment.succeeded") == "ignored"
    assert send(client, None, "on_hold", sub="sub_9", at=3) == "on_hold"


@needs_db
def test_old_subscription_ending_keeps_the_new_one(account):
    client = TestClient(app)
    send(client, account, "active", cancel_at_next_billing_date=True)
    assert send(client, account, "active", sub="sub_2", product="pdt_team", at=1) == "active"
    assert send(client, account, "expired", at=2).startswith("ignored")
    assert send(client, account, "failed", sub="sub_3", at=3).startswith("ignored")
    assert client.get("/account/billing").json()["plan"] == "team"


@needs_db
def test_forged_webhook_changes_nothing(account):
    client = TestClient(app)
    body = json.dumps({"type": "subscription.active", "data": {"subscription_id": "s", "status": "active",
                       "product_id": "pdt_pro", "metadata": {"user_id": account}}}).encode()
    other = base64.b64encode(b"x" * 32).decode()
    assert client.post("/billing/webhook/dodo", content=body, headers=signed(body, key=other)).status_code == 400
    assert client.get("/account/billing").json()["plan"] == "free"
