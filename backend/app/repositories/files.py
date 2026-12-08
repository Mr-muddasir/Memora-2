"""Private file storage abstraction + local filesystem adapter (FR-BE-06, PRD §13).

All storage keys are server-generated (`<bucket>/<owner_id>/<memory_id>/<uuid>.<ext>`).
Client filenames are NEVER used on disk (PRD §13).
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path
from typing import Protocol
from uuid import UUID, uuid4

import httpx

from app.domain.errors import NotFoundError, ValidationFailedError

_SAFE_KEY = re.compile(r"^[a-z0-9\-]+/[0-9a-f\-]{36}/[0-9a-f\-]{36}/[0-9a-f\-]{36}\.[a-z0-9]{2,5}$")


def build_storage_key(bucket: str, owner_id: UUID, memory_id: UUID, extension: str) -> str:
    """Generate a validated, random storage key scoped by bucket, owner, and memory."""
    ext = extension.lstrip(".").lower()
    key = f"{bucket}/{owner_id}/{memory_id}/{uuid4()}.{ext}"
    if not _SAFE_KEY.fullmatch(key):
        raise ValidationFailedError("Invalid storage key parameters.")
    return key


class FileStorage(Protocol):
    """Port for private binary object storage (voice audio and photos)."""

    async def put(self, key: str, data: bytes, *, content_type: str) -> None: ...

    async def get(self, key: str) -> bytes: ...

    async def delete(self, key: str) -> None: ...

    async def delete_for_owner(self, owner_id: UUID) -> None: ...


class LocalFileStorage:
    """Path-traversal-safe local file store for development and tests."""

    def __init__(self, root_dir: str | Path) -> None:
        self._root = Path(root_dir).resolve()
        self._root.mkdir(parents=True, exist_ok=True)

    def _resolve(self, key: str) -> Path:
        """Validate key format and ensure resolved path stays strictly inside `_root`."""
        if not _SAFE_KEY.fullmatch(key):
            raise ValidationFailedError("Invalid storage reference.")
        target = (self._root / key).resolve()
        if not target.is_relative_to(self._root):
            raise ValidationFailedError("Invalid storage reference.")
        return target

    async def put(self, key: str, data: bytes, *, content_type: str) -> None:
        """Write binary bytes to a validated path under `_root`."""
        _ = content_type
        target = self._resolve(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

    async def get(self, key: str) -> bytes:
        """Read binary bytes for `key`, raising 404 if the file is missing."""
        target = self._resolve(key)
        if not target.is_file():
            raise NotFoundError()
        return target.read_bytes()

    async def delete(self, key: str) -> None:
        """Delete a single stored file if it exists (idempotent)."""
        target = self._resolve(key)
        target.unlink(missing_ok=True)

    async def delete_for_owner(self, owner_id: UUID) -> None:
        """Remove all stored files belonging to `owner_id` across every bucket."""
        uid = str(owner_id)
        for bucket_dir in self._root.iterdir():
            if bucket_dir.is_dir():
                owner_dir = (bucket_dir / uid).resolve()
                if owner_dir.is_relative_to(self._root) and owner_dir.is_dir():
                    shutil.rmtree(owner_dir, ignore_errors=True)


class SupabaseFileStorage:
    """Production private bucket adapter for Supabase Storage (FR-BE-06)."""

    def __init__(
        self,
        *,
        supabase_url: str,
        service_key: str,
        buckets: tuple[str, ...],
        http: httpx.AsyncClient,
    ) -> None:
        self._base = f"{supabase_url.rstrip('/')}/storage/v1"
        self._headers = {
            "apikey": service_key,
            "Authorization": f"Bearer {service_key}",
        }
        self._buckets = buckets
        self._http = http

    async def put(self, key: str, data: bytes, *, content_type: str) -> None:
        """Upload binary data to a private Supabase Storage bucket."""
        if not _SAFE_KEY.fullmatch(key):
            raise ValidationFailedError("Invalid storage reference.")
        res = await self._http.post(
            f"{self._base}/object/{key}",
            headers={**self._headers, "Content-Type": content_type, "x-upsert": "true"},
            content=data,
            timeout=30.0,
        )
        res.raise_for_status()

    async def get(self, key: str) -> bytes:
        """Download binary data from a private Supabase Storage bucket."""
        if not _SAFE_KEY.fullmatch(key):
            raise ValidationFailedError("Invalid storage reference.")
        res = await self._http.get(
            f"{self._base}/object/{key}", headers=self._headers, timeout=30.0
        )
        if res.status_code == 404:  # noqa: PLR2004
            raise NotFoundError()
        res.raise_for_status()
        return res.content

    async def delete(self, key: str) -> None:
        """Delete a single object from Supabase Storage."""
        if not _SAFE_KEY.fullmatch(key):
            return
        await self._http.delete(f"{self._base}/object/{key}", headers=self._headers, timeout=15.0)

    async def delete_for_owner(self, owner_id: UUID) -> None:
        """List and batch-delete all objects under `owner_id/` in every configured bucket."""
        uid = str(owner_id)
        for bucket in self._buckets:
            res = await self._http.post(
                f"{self._base}/object/list/{bucket}",
                headers=self._headers,
                json={"prefix": f"{uid}/", "limit": 1000},
                timeout=15.0,
            )
            if res.status_code == 200:  # noqa: PLR2004
                prefixes = [f"{uid}/{item['name']}" for item in res.json() if "name" in item]
                if prefixes:
                    await self._http.request(
                        "DELETE",
                        f"{self._base}/object/{bucket}",
                        headers=self._headers,
                        json={"prefixes": prefixes},
                        timeout=15.0,
                    )
