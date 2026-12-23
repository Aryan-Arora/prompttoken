-- Product analytics: how often each feature is used, per day. Rows are daily counters keyed by an
-- event name and a few coarse, allow-listed properties. No prompt text, user id, IP address, cookie
-- or device identifier is stored, so a row cannot be traced to a person.
CREATE TABLE IF NOT EXISTS product_events (
    day date NOT NULL,
    name text NOT NULL,
    props jsonb NOT NULL DEFAULT '{}'::jsonb,
    count integer NOT NULL DEFAULT 0 CHECK (count >= 0),
    PRIMARY KEY (day, name, props)
);
