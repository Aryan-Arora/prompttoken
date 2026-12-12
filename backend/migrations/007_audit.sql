-- Audit receipts: for each counted compression, SHA-256 hashes of the text before and after, what kind
-- of change was made and which warnings were shown. The text itself is still never stored; the hashes
-- let an account holder prove later which input produced which output.
ALTER TABLE usage_events ADD COLUMN IF NOT EXISTS receipt_id uuid;
ALTER TABLE usage_events ADD COLUMN IF NOT EXISTS original_sha256 text;
ALTER TABLE usage_events ADD COLUMN IF NOT EXISTS compressed_sha256 text;
ALTER TABLE usage_events ADD COLUMN IF NOT EXISTS removed_spans integer;
ALTER TABLE usage_events ADD COLUMN IF NOT EXISTS warning_codes text[];
ALTER TABLE usage_events ADD COLUMN IF NOT EXISTS engine_version text;

CREATE UNIQUE INDEX IF NOT EXISTS usage_events_receipt_idx ON usage_events (receipt_id) WHERE receipt_id IS NOT NULL;
