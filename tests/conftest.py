from __future__ import annotations

import os
from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient

os.environ.setdefault("ENV", "test")
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"
os.environ["REDIS_URL"] = "redis://localhost:6379/15"
os.environ["JWT_SECRET"] = "test-secret-test-secret-test-secret"
os.environ["STORAGE_BACKEND"] = "local"
os.environ["STORAGE_LOCAL_PATH"] = "./data/test-storage"


@pytest.fixture(autouse=True)
async def _reset_state() -> AsyncIterator[None]:
    from app.core.rate_limit import limiter
    from app.db import models  # noqa: F401 -- populate Base.metadata
    from app.db.base import Base
    from app.db.session import dispose_engine, get_engine

    limiter.reset()
    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield
    limiter.reset()
    await dispose_engine()


@pytest.fixture
async def client(monkeypatch) -> AsyncIterator[AsyncClient]:
    """Test client with ARQ and storage stubbed out so tests don't need Redis/MinIO."""

    class _FakeArq:
        async def enqueue_job(self, *_args, **_kwargs) -> None:
            return None

        async def close(self) -> None:
            return None

    class _FakeStorage:
        def __init__(self) -> None:
            self._data: dict[str, bytes] = {}

        async def put(self, key: str, data: bytes, _content_type: str) -> None:
            self._data[key] = data

        async def get(self, key: str) -> bytes:
            return self._data[key]

        async def delete(self, key: str) -> None:
            self._data.pop(key, None)

        async def presigned_url(self, _key: str, _expires_in: int = 900) -> str | None:
            return None

    from app.api import deps
    from app.services import storage as storage_mod

    fake_arq = _FakeArq()
    fake_storage = _FakeStorage()
    monkeypatch.setattr(storage_mod, "_storage", fake_storage, raising=False)
    monkeypatch.setattr(storage_mod, "get_storage", lambda: fake_storage)

    from app.main import create_app

    app = create_app()
    app.dependency_overrides[deps.get_arq] = lambda: fake_arq

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as c:
        yield c
