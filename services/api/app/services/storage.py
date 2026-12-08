"""Private object storage: local filesystem for dev, Supabase Storage in prod.

The API is the only reader/writer. Files are never served from a public bucket;
downloads go through a short-lived signed URL (Supabase) or an authenticated
API route (local).
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Protocol

import httpx

from app.core.config import Settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class StorageError(RuntimeError):
    pass


class Storage(Protocol):
    async def write(self, path: str, data: bytes, *, content_type: str) -> None: ...

    async def read(self, path: str) -> bytes: ...

    async def delete(self, path: str) -> None: ...

    async def signed_url(self, path: str, *, ttl_seconds: int) -> str | None: ...


class LocalStorage:
    """Writes under `.localdb/storage`. No Docker, no network."""

    def __init__(self, root: Path) -> None:
        self._root = root

    def _resolve(self, path: str) -> Path:
        candidate = (self._root / path).resolve()
        root = self._root.resolve()
        if root not in candidate.parents and candidate != root:
            raise StorageError("invalid storage path")
        return candidate

    async def write(self, path: str, data: bytes, *, content_type: str) -> None:
        target = self._resolve(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        await asyncio.to_thread(target.write_bytes, data)

    async def read(self, path: str) -> bytes:
        target = self._resolve(path)
        if not target.exists():
            raise StorageError("object not found")
        return await asyncio.to_thread(target.read_bytes)

    async def delete(self, path: str) -> None:
        target = self._resolve(path)
        if target.exists():
            await asyncio.to_thread(target.unlink)

    async def signed_url(self, path: str, *, ttl_seconds: int) -> str | None:
        # Local mode streams through an authenticated API route instead.
        return None


class SupabaseStorage:
    """Supabase Storage REST API with the service role key (private bucket)."""

    def __init__(self, settings: Settings) -> None:
        self._base = f"{settings.supabase_url.rstrip('/')}/storage/v1"
        self._bucket = settings.storage_bucket_resumes
        self._key = settings.supabase_service_role_key
        if not self._base or not self._key:
            raise StorageError("Supabase storage requires SUPABASE_URL and service role key")

    @property
    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self._key}", "apikey": self._key}

    async def write(self, path: str, data: bytes, *, content_type: str) -> None:
        url = f"{self._base}/object/{self._bucket}/{path}"
        headers = {**self._headers, "Content-Type": content_type, "x-upsert": "true"}
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(url, content=data, headers=headers)
        if response.status_code >= 300:
            logger.warning("storage_write_failed", status=response.status_code)
            raise StorageError("storage write failed")

    async def read(self, path: str) -> bytes:
        url = f"{self._base}/object/{self._bucket}/{path}"
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.get(url, headers=self._headers)
        if response.status_code >= 300:
            raise StorageError("object not found")
        return response.content

    async def delete(self, path: str) -> None:
        url = f"{self._base}/object/{self._bucket}/{path}"
        async with httpx.AsyncClient(timeout=30) as client:
            await client.delete(url, headers=self._headers)

    async def signed_url(self, path: str, *, ttl_seconds: int) -> str | None:
        url = f"{self._base}/object/sign/{self._bucket}/{path}"
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(
                url, headers=self._headers, json={"expiresIn": ttl_seconds}
            )
        if response.status_code >= 300:
            logger.warning("storage_sign_failed", status=response.status_code)
            return None
        signed = response.json().get("signedURL")
        if not isinstance(signed, str):
            return None
        return f"{self._base}{signed}"


def build_storage(settings: Settings) -> Storage:
    if settings.storage_backend == "supabase":
        return SupabaseStorage(settings)
    return LocalStorage(settings.local_storage_root)
