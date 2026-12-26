-- Token savings that people chose to share from their own computers (Claude Code, Codex, Cursor and the
-- Mac app). These are self-reported daily totals, so they stay apart from usage_events, which the server
-- counts itself. No text, file name, IP address or device detail is stored: a computer is a hash of a
-- random id it made when sharing was switched on. user_id is set only if the person connects an account.
CREATE TABLE IF NOT EXISTS shared_computers (
    id_hash text PRIMARY KEY,
    user_id text,
    created_at timestamptz NOT NULL DEFAULT now(),
    last_sent_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS shared_computers_user_idx ON shared_computers (user_id) WHERE user_id IS NOT NULL;

CREATE TABLE IF NOT EXISTS shared_savings (
    id_hash text NOT NULL REFERENCES shared_computers (id_hash) ON DELETE CASCADE,
    day date NOT NULL,
    app text NOT NULL,
    runs integer NOT NULL CHECK (runs > 0),
    tokens_saved bigint NOT NULL,
    PRIMARY KEY (id_hash, day, app)
);

CREATE INDEX IF NOT EXISTS shared_savings_day_idx ON shared_savings (day);

-- One-time codes that connect a computer to the account that made them. Only a hash is kept.
CREATE TABLE IF NOT EXISTS shared_codes (
    code_hash text PRIMARY KEY,
    user_id text NOT NULL,
    expires_at timestamptz NOT NULL
);
