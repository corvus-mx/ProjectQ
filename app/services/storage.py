from __future__ import annotations

import asyncio
import uuid
from abc import ABC, abstractmethod
from datetime import UTC, datetime
from pathlib import Path

from app.core.config import Settings, get_settings


def new_storage_key(prefix: str, filename: str) -> str:
    now = datetime.now(UTC)
    token = uuid.uuid4().hex
    safe_name = Path(filename).name.replace("/", "_").replace("\\", "_")
    return f"{prefix}/{now:%Y/%m/%d}/{token}-{safe_name}"


class Storage(ABC):
    @abstractmethod
    async def put(self, key: str, data: bytes, content_type: str) -> None: ...

    @abstractmethod
    async def get(self, key: str) -> bytes: ...

    @abstractmethod
    async def delete(self, key: str) -> None: ...

    @abstractmethod
    async def presigned_url(self, key: str, expires_in: int = 900) -> str | None:
        """Return a temporary URL for download. `None` if the backend doesn't support it."""


class LocalStorage(Storage):
    def __init__(self, base_path: str) -> None:
        self.base = Path(base_path).resolve()
        self.base.mkdir(parents=True, exist_ok=True)

    def _full(self, key: str) -> Path:
        p = (self.base / key).resolve()
        if not str(p).startswith(str(self.base)):
            raise ValueError("storage key escapes base path")
        return p

    async def put(self, key: str, data: bytes, content_type: str) -> None:
        path = self._full(key)
        path.parent.mkdir(parents=True, exist_ok=True)

        def _write() -> None:
            path.write_bytes(data)

        await asyncio.to_thread(_write)

    async def get(self, key: str) -> bytes:
        path = self._full(key)
        return await asyncio.to_thread(path.read_bytes)

    async def delete(self, key: str) -> None:
        path = self._full(key)
        await asyncio.to_thread(lambda: path.unlink(missing_ok=True))

    async def presigned_url(self, key: str, expires_in: int = 900) -> str | None:
        return None


class S3Storage(Storage):
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def _session(self):  # type: ignore[no-untyped-def]
        import aioboto3

        return aioboto3.Session()

    def _client_kwargs(self) -> dict[str, object]:
        s = self._settings
        kwargs: dict[str, object] = {
            "region_name": s.s3_region,
            "aws_access_key_id": s.s3_access_key,
            "aws_secret_access_key": s.s3_secret_key,
        }
        if s.s3_endpoint_url:
            kwargs["endpoint_url"] = s.s3_endpoint_url
        return kwargs

    async def put(self, key: str, data: bytes, content_type: str) -> None:
        async with self._session().client("s3", **self._client_kwargs()) as s3:
            await s3.put_object(
                Bucket=self._settings.s3_bucket,
                Key=key,
                Body=data,
                ContentType=content_type,
            )

    async def get(self, key: str) -> bytes:
        async with self._session().client("s3", **self._client_kwargs()) as s3:
            obj = await s3.get_object(Bucket=self._settings.s3_bucket, Key=key)
            async with obj["Body"] as body:
                return await body.read()

    async def delete(self, key: str) -> None:
        async with self._session().client("s3", **self._client_kwargs()) as s3:
            await s3.delete_object(Bucket=self._settings.s3_bucket, Key=key)

    async def presigned_url(self, key: str, expires_in: int = 900) -> str | None:
        async with self._session().client("s3", **self._client_kwargs()) as s3:
            return await s3.generate_presigned_url(
                "get_object",
                Params={"Bucket": self._settings.s3_bucket, "Key": key},
                ExpiresIn=expires_in,
            )


_storage: Storage | None = None


def get_storage() -> Storage:
    global _storage
    if _storage is None:
        s = get_settings()
        if s.storage_backend == "local":
            _storage = LocalStorage(s.storage_local_path)
        else:
            _storage = S3Storage(s)
    return _storage
