"""Remove a person's Neon Auth sign-in.

Managed Better Auth keeps its self-service /delete-user endpoint disabled and offers no setting for it,
so the sign-in is removed here. Neon keeps it in the neon_auth schema of our own database, where
sessions and the password hash go with it (ON DELETE CASCADE).
"""

from fastapi import HTTPException

from .saved_runs import connection


def delete(user_id: str) -> None:
    """Delete the sign-in with this id. One that is already gone is not an error, so a retry works."""
    try:
        with connection() as conn, conn.cursor() as cur:
            cur.execute('DELETE FROM neon_auth."user" WHERE id::text = %s', (user_id,))
    except HTTPException as exc:
        raise HTTPException(status_code=503, detail="Your saved data was deleted, but your sign-in could not be "
                                                    "removed. Try deleting the account again.") from exc
