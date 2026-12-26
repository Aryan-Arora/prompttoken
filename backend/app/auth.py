"""Neon Auth JWT verification for account-only API routes."""

import os
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

import jwt
from dotenv import load_dotenv
from fastapi import Header, HTTPException


# Local development uses the environment created by the Vercel integration.
# Hosted deployments receive the same variables directly from Vercel.
load_dotenv(Path(__file__).resolve().parents[2] / ".env.local", override=False)


def _auth_settings() -> tuple[str, str]:
    base_url = os.getenv("NEON_AUTH_BASE_URL", "").rstrip("/")
    if not base_url:
        raise HTTPException(status_code=503, detail="Account access is not configured.")
    parsed = urlsplit(base_url)
    issuer = f"{parsed.scheme}://{parsed.netloc}"
    jwks_url = os.getenv("NEON_AUTH_JWKS_URL") or f"{base_url}/.well-known/jwks.json"
    return issuer, jwks_url


@lru_cache(maxsize=2)
def _jwks_client(jwks_url: str) -> jwt.PyJWKClient:
    return jwt.PyJWKClient(jwks_url, cache_keys=True, lifespan=3600)


def verify_access_token(token: str) -> dict:
    issuer, jwks_url = _auth_settings()
    try:
        signing_key = _jwks_client(jwks_url).get_signing_key_from_jwt(token)
        return jwt.decode(
            token,
            signing_key.key,
            algorithms=["EdDSA"],
            issuer=issuer,
            audience=issuer,  # Neon sets both to the auth URL's origin; PyJWT refuses an `aud` nobody asked for
            options={"require": ["sub", "exp", "iat", "aud"]},
        )
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=401, detail="Invalid or expired account session.") from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Account verification is temporarily unavailable.") from exc


def get_current_user(authorization: str | None = Header(default=None)) -> dict:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Sign in to use this feature.")
    token = authorization[7:].strip()
    if not token:
        raise HTTPException(status_code=401, detail="Sign in to use this feature.")
    return verify_access_token(token)
