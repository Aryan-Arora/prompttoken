"""Sign-in tokens shaped like the ones Neon Auth issues (https://neon.com/docs/auth/guides/plugins/jwt)."""
import time
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi import HTTPException

from app import auth

ORIGIN = "https://ep-example.neonauth.us-east-1.aws.neon.tech"
KEY = Ed25519PrivateKey.generate()


@pytest.fixture(autouse=True)
def neon(monkeypatch):
    monkeypatch.setenv("NEON_AUTH_BASE_URL", f"{ORIGIN}/neondb/auth")
    monkeypatch.delenv("NEON_AUTH_JWKS_URL", raising=False)
    signing_key = SimpleNamespace(key=KEY.public_key())
    monkeypatch.setattr(auth, "_jwks_client", lambda url: SimpleNamespace(get_signing_key_from_jwt=lambda token: signing_key))


def token(key=KEY, **changes):
    now = int(time.time())
    claims = {"sub": "user-1", "email": "person@example.com", "emailVerified": False, "role": "authenticated",
              "iat": now, "exp": now + 900, "iss": ORIGIN, "aud": ORIGIN, **changes}
    return jwt.encode({k: v for k, v in claims.items() if v is not None}, key, algorithm="EdDSA")


def test_a_neon_token_is_accepted():
    assert auth.verify_access_token(token())["sub"] == "user-1"


@pytest.mark.parametrize("changes", [
    {"aud": "https://other.example"}, {"aud": None}, {"iss": "https://other.example"}, {"exp": 1}, {"sub": None},
])
def test_other_tokens_are_refused(changes):
    with pytest.raises(HTTPException) as refused:
        auth.verify_access_token(token(**changes))
    assert refused.value.status_code == 401


def test_a_token_signed_by_someone_else_is_refused():
    with pytest.raises(HTTPException) as refused:
        auth.verify_access_token(token(key=Ed25519PrivateKey.generate()))
    assert refused.value.status_code == 401
