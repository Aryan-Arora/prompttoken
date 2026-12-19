-- Feedback typed into the site's "Send feedback" box. The message is what the person chose to send;
-- a contact address is stored only if they typed one. No IP address, cookie or device id is kept.
CREATE TABLE IF NOT EXISTS feedback (
    id bigserial PRIMARY KEY,
    created_at timestamptz NOT NULL DEFAULT now(),
    kind text NOT NULL CHECK (kind IN ('bug', 'idea', 'praise', 'other')),
    page text NOT NULL DEFAULT 'other',
    message text NOT NULL CHECK (char_length(message) BETWEEN 1 AND 2000),
    contact text CHECK (contact IS NULL OR char_length(contact) <= 200),
    user_id text
);
CREATE INDEX IF NOT EXISTS feedback_created_idx ON feedback (created_at DESC);
