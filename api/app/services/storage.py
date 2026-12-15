"""Supabase Storage over its REST API (the service role key never leaves the server)."""

from __future__ import annotations

from typing import Protocol

import httpx

from app.config import Settings


class Storage(Protocol):
    async def upload(self, bucket: str, path: str, data: bytes, content_type: str) -> None: ...

    async def download(self, bucket: str, path: str) -> bytes: ...


class SupabaseStorage:
    def __init__(self, settings: Settings) -> None:
        self.base = settings.supabase_url.rstrip("/") + "/storage/v1"
        self.key = settings.supabase_service_role_key

    async def upload(self, bucket: str, path: str, data: bytes, content_type: str) -> None:
        if not self.key:
            raise RuntimeError("SUPABASE_SERVICE_ROLE_KEY is not set")
        async with httpx.AsyncClient(timeout=20) as client:
            r = await client.post(
                f"{self.base}/object/{bucket}/{path}",
                content=data,
                headers={
                    "Authorization": f"Bearer {self.key}",
                    "apikey": self.key,
                    "Content-Type": content_type,
                    "x-upsert": "false",
                },
            )
            r.raise_for_status()

    async def download(self, bucket: str, path: str) -> bytes:
        if not self.key:
            raise RuntimeError("SUPABASE_SERVICE_ROLE_KEY is not set")
        async with httpx.AsyncClient(timeout=20) as client:
            r = await client.get(
                f"{self.base}/object/{bucket}/{path}",
                headers={"Authorization": f"Bearer {self.key}", "apikey": self.key},
            )
            r.raise_for_status()
            return r.content
