"""Trusted browser origins for CORS and authenticated mutations."""

from fastapi import HTTPException, Request


TRUSTED_BROWSER_ORIGINS = (
    "https://toksnip.com",
    "https://www.toksnip.com",
    # Stays trusted: SDK 0.2.0 and older links use this address.
    "https://toksnip.vercel.app",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
)


def require_trusted_browser_origin(request: Request) -> None:
    """Reject cross-origin browser mutations while allowing non-browser API clients."""
    origin = request.headers.get("origin")
    if origin is not None and origin not in TRUSTED_BROWSER_ORIGINS:
        raise HTTPException(status_code=403, detail="Origin is not allowed.")
