"""The production path: Supabase signs tokens with an asymmetric key (ES256), and we verify them
with the public key from the project's JWKS endpoint."""

from __future__ import annotations

import time
import uuid
from types import SimpleNamespace
from typing import Any

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec

from app import auth
from app.config import Settings

SUPABASE_URL = "https://abc.supabase.co"
ISSUER = SUPABASE_URL + "/auth/v1"


@pytest.fixture
def keypair(monkeypatch: pytest.MonkeyPatch) -> ec.EllipticCurvePrivateKey:
    private = ec.generate_private_key(ec.SECP256R1())
    fake = SimpleNamespace(get_signing_key_from_jwt=lambda _t: SimpleNamespace(key=private.public_key()))
    seen: list[str] = []

    def client(url: str) -> Any:
        seen.append(url)
        return fake

    monkeypatch.setattr(auth, "_jwks_client", client)
    return private


def token(private: ec.EllipticCurvePrivateKey, **over: Any) -> str:
    now = int(time.time())
    claims = {"sub": str(uuid.uuid4()), "aud": "authenticated", "iss": ISSUER, "exp": now + 60, "iat": now, **over}
    return jwt.encode(claims, private, algorithm="ES256", headers={"kid": "k1"})


async def test_es256_token_verifies(keypair: ec.EllipticCurvePrivateKey) -> None:
    claims = await auth.verify_token(token(keypair), Settings(supabase_url=SUPABASE_URL))
    assert claims["aud"] == "authenticated"


@pytest.mark.parametrize("over", [{"iss": "https://evil.example/auth/v1"}, {"aud": "anon"}, {"exp": 1}])
async def test_es256_rejects_wrong_issuer_audience_or_expired(
    keypair: ec.EllipticCurvePrivateKey, over: dict[str, Any]
) -> None:
    with pytest.raises(jwt.PyJWTError):
        await auth.verify_token(token(keypair, **over), Settings(supabase_url=SUPABASE_URL))


async def test_hs256_needs_the_secret() -> None:
    t = jwt.encode({"sub": "x", "aud": "authenticated"}, "s" * 40, algorithm="HS256")
    with pytest.raises(jwt.PyJWTError):
        await auth.verify_token(t, Settings(supabase_jwt_secret=""))


async def test_alg_none_is_rejected() -> None:
    t = jwt.encode({"sub": "x", "aud": "authenticated"}, "", algorithm="none")
    with pytest.raises(jwt.PyJWTError):
        await auth.verify_token(t, Settings(supabase_url=SUPABASE_URL))
