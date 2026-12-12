-- Team plan seats. The owner pays; members share the owner's monthly API allowance.
-- A member's email is kept only to show the owner who is on the team, and goes when they leave.
CREATE TABLE IF NOT EXISTS team_members (
    member_id text PRIMARY KEY,          -- an account belongs to at most one team
    owner_id text NOT NULL,
    email text,
    joined_at timestamptz NOT NULL DEFAULT now(),
    CHECK (member_id <> owner_id)
);

CREATE INDEX IF NOT EXISTS team_members_owner_idx ON team_members (owner_id);

-- Single-use invite links, valid for 7 days.
CREATE TABLE IF NOT EXISTS team_invites (
    code_hash text PRIMARY KEY,          -- sha256 of the code: a database leak gives no usable links
    owner_id text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    expires_at timestamptz NOT NULL,
    used_by text
);

CREATE INDEX IF NOT EXISTS team_invites_owner_idx ON team_invites (owner_id);
