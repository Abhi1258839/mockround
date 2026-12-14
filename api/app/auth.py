from __future__ import annotations

import asyncio
from dataclasses import dataclass
from functools import lru_cache
from typing import Annotated, Any
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, Request, status

from app.config import Settings, get_settings


@dataclass(frozen=True)
class CurrentUser:
    id: UUID
    email: str | None
    name: str | None


@lru_cache
def _jwks_client(url: str) -> jwt.PyJWKClient:
    # Keys are cached in memory for 10 minutes, matching Supabase's own edge cache.
    return jwt.PyJWKClient(url, cache_keys=True, lifespan=600)


async def verify_token(token: str, settings: Settings) -> dict[str, Any]:
    """Check a Supabase access token and return its claims. Raises jwt.PyJWTError if invalid."""
    header = jwt.get_unverified_header(token)
    alg = header.get("alg")
    if alg == "HS256":
        if not settings.supabase_jwt_secret:
            raise jwt.InvalidTokenError("HS256 tokens need SUPABASE_JWT_SECRET")
        return jwt.decode(token, settings.supabase_jwt_secret, algorithms=["HS256"], audience="authenticated")
    if alg not in ("ES256", "RS256"):
        raise jwt.InvalidTokenError(f"Unsupported algorithm {alg}")
    if not settings.supabase_url:
        raise jwt.InvalidTokenError("SUPABASE_URL is not set")
    issuer = settings.supabase_url.rstrip("/") + "/auth/v1"
    client = _jwks_client(issuer + "/.well-known/jwks.json")
    key = await asyncio.to_thread(client.get_signing_key_from_jwt, token)
    return jwt.decode(token, key.key, algorithms=[alg], audience="authenticated", issuer=issuer)


async def get_current_user(request: Request, settings: Annotated[Settings, Depends(get_settings)]) -> CurrentUser:
    auth = request.headers.get("authorization", "")
    scheme, _, token = auth.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sign in first", headers={"WWW-Authenticate": "Bearer"})
    try:
        claims = await verify_token(token, settings)
        user_id = UUID(claims["sub"])
    except (jwt.PyJWTError, KeyError, ValueError) as e:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Your sign-in has expired. Sign in again.") from e
    meta = claims.get("user_metadata") or {}
    return CurrentUser(id=user_id, email=claims.get("email"), name=meta.get("full_name") or meta.get("name"))


User = Annotated[CurrentUser, Depends(get_current_user)]
