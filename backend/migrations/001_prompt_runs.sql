CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TABLE IF NOT EXISTS prompt_runs (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id text NOT NULL,
    kind text NOT NULL CHECK (kind IN ('analysis', 'compression')),
    title text NOT NULL CHECK (char_length(title) BETWEEN 1 AND 120),
    original_text text NOT NULL,
    result jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS prompt_runs_user_created_idx
    ON prompt_runs (user_id, created_at DESC);
