"""Supabase Storage over its REST API (the service role key never leaves the server)."""

from __future__ import annotations

import logging
from typing import Protocol

import httpx

from app.config import Settings

log = logging.getLogger(__name__)


class Storage(Protocol):
    async def upload(self, bucket: str, path: str, data: bytes, content_type: str) -> None: ...

    async def download(self, bucket: str, path: str) -> bytes: ...


class SupabaseStorage:
    def __init__(self, settings: Settings) -> None:
        self.base = settings.supabase_url.rstrip("/") + "/storage/v1"
        self.key = settings.supabase_service_role_key.strip()

    def _headers(self) -> dict[str, str]:
        if not self.key:
            raise RuntimeError("SUPABASE_SERVICE_ROLE_KEY is not set")
        headers = {"apikey": self.key}
        # New-style secret keys (sb_secret_...) are not JWTs: sent as a Bearer token Storage rejects them
        # ("Invalid Compact JWS"). With only the apikey header, Supabase's gateway signs the request as
        # service_role itself. Old JWT-style service_role keys still go in Authorization as before.
        if not self.key.startswith("sb_"):
            headers["Authorization"] = f"Bearer {self.key}"
        return headers

    async def _ensure_bucket(self, client: httpx.AsyncClient, bucket: str) -> None:
        r = await client.post(
            f"{self.base}/bucket", json={"id": bucket, "name": bucket, "public": False}, headers=self._headers()
        )
        if r.status_code >= 400 and "already exists" not in r.text.lower():
            log.error("creating storage bucket %s failed: %s %s", bucket, r.status_code, r.text[:300])

    async def upload(self, bucket: str, path: str, data: bytes, content_type: str) -> None:
        headers = {**self._headers(), "Content-Type": content_type, "x-upsert": "false"}
        async with httpx.AsyncClient(timeout=30) as client:
            url = f"{self.base}/object/{bucket}/{path}"
            r = await client.post(url, content=data, headers=headers)
            if r.status_code in (400, 404) and "bucket not found" in r.text.lower():
                await self._ensure_bucket(client, bucket)
                r = await client.post(url, content=data, headers=headers)
            if r.status_code >= 400:
                log.error("storage upload failed: %s %s", r.status_code, r.text[:300])
            r.raise_for_status()

    async def download(self, bucket: str, path: str) -> bytes:
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.get(f"{self.base}/object/{bucket}/{path}", headers=self._headers())
            if r.status_code >= 400:
                log.error("storage download failed: %s %s", r.status_code, r.text[:300])
            r.raise_for_status()
            return r.content
