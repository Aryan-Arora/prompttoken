-- Per-account preferences: the input price used to turn saved tokens into money, and the opt-in
-- weekly savings email. The email address is stored only while the weekly email is switched on.
CREATE TABLE IF NOT EXISTS account_settings (
    user_id text PRIMARY KEY,
    price_model text,
    price_per_million numeric(12, 4) CHECK (price_per_million IS NULL OR price_per_million >= 0),
    weekly_email boolean NOT NULL DEFAULT false,
    email text,
    unsubscribe_token text UNIQUE,
    last_weekly_sent_at timestamptz,
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS account_settings_weekly_idx ON account_settings (weekly_email, last_weekly_sent_at);
