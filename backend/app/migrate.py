"""Apply database migrations: `python -m app.migrate` (needs DATABASE_URL).

Every file in backend/migrations is written to be safe to run again (IF NOT EXISTS), and the
files run in name order. Applied files are recorded in schema_migrations with their checksum, so a
later run applies only new ones. A Postgres advisory lock stops two runs from overlapping.

The GitHub workflow .github/workflows/migrate.yml runs this when a migration lands on main, so a
deploy no longer needs migrations applied by hand.
"""
import hashlib
import os
import sys
from pathlib import Path

MIGRATIONS = Path(__file__).resolve().parents[1] / "migrations"
LOCK_ID = 7_401_202_612  # any fixed number; shared by every run of this script


def pending(applied: dict[str, str]) -> list[Path]:
    files = sorted(MIGRATIONS.glob("*.sql"))
    out = []
    for path in files:
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if applied.get(path.name) == digest:
            continue
        out.append(path)
    return out


def run(database_url: str, dry_run: bool = False) -> list[str]:
    import psycopg

    done = []
    with psycopg.connect(database_url, autocommit=True) as conn, conn.cursor() as cur:
        cur.execute("SELECT pg_advisory_lock(%s)", (LOCK_ID,))
        try:
            cur.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations (name text PRIMARY KEY, sha256 text NOT NULL, "
                "applied_at timestamptz NOT NULL DEFAULT now())")
            cur.execute("SELECT name, sha256 FROM schema_migrations")
            applied = dict(cur.fetchall())
            for path in pending(applied):
                done.append(path.name)
                if dry_run:
                    continue
                sql = path.read_text()
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                with conn.transaction():
                    cur.execute(sql)
                    cur.execute(
                        "INSERT INTO schema_migrations (name, sha256) VALUES (%s, %s) "
                        "ON CONFLICT (name) DO UPDATE SET sha256 = EXCLUDED.sha256, applied_at = now()",
                        (path.name, digest))
        finally:
            cur.execute("SELECT pg_advisory_unlock(%s)", (LOCK_ID,))
    return done


def main(argv: list[str]) -> int:
    url = os.getenv("DATABASE_URL")
    if not url:
        print("DATABASE_URL is not set; nothing to do.")
        return 0 if "--allow-missing" in argv else 1
    names = run(url, dry_run="--dry-run" in argv)
    verb = "Would apply" if "--dry-run" in argv else "Applied"
    print(f"{verb} {len(names)} migration(s): {', '.join(names) if names else 'none'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
