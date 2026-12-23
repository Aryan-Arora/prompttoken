-- Plans and subscriptions. One row per account that has ever started a checkout; accounts without a
-- row are on the free plan. Card details never reach Toksnip: the payment provider holds them.
CREATE TABLE IF NOT EXISTS subscriptions (
    user_id text PRIMARY KEY,
    plan text NOT NULL DEFAULT 'free',
    status text NOT NULL DEFAULT 'none',
    provider text,
    customer_id text,
    subscription_id text,
    current_period_end timestamptz,
    portal_url text,
    last_event_at timestamptz,  -- newest provider event applied; older ones arriving late are skipped
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS subscriptions_subscription_idx ON subscriptions (provider, subscription_id);

-- Webhook deliveries already applied, so a retried delivery is not applied twice.
CREATE TABLE IF NOT EXISTS billing_events (
    provider text NOT NULL,
    event_id text NOT NULL,
    received_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (provider, event_id)
);
