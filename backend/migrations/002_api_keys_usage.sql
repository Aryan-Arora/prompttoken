-- API keys and usage counts. No prompt text is stored here: only token counts per request.
CREATE TABLE IF NOT EXISTS api_keys (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id text NOT NULL,
    name text NOT NULL CHECK (char_length(name) BETWEEN 1 AND 60),
    prefix text NOT NULL,
    key_hash text NOT NULL UNIQUE,
    created_at timestamptz NOT NULL DEFAULT now(),
    last_used_at timestamptz,
    revoked_at timestamptz
);

CREATE INDEX IF NOT EXISTS api_keys_user_idx ON api_keys (user_id, created_at DESC);

CREATE TABLE IF NOT EXISTS usage_events (
    id bigserial PRIMARY KEY,
    user_id text NOT NULL,
    api_key_id uuid REFERENCES api_keys (id) ON DELETE SET NULL,
    source text NOT NULL CHECK (source IN ('api', 'web')),
    method text NOT NULL,
    route text,
    tokens_before integer NOT NULL CHECK (tokens_before >= 0),
    tokens_after integer NOT NULL CHECK (tokens_after >= 0),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS usage_events_user_created_idx ON usage_events (user_id, created_at DESC);
