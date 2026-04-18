from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.db.models import Conversion, ConversionStatus, User
from app.db.session import session_scope
from app.services import storage as storage_mod


@pytest.mark.asyncio
async def test_cleanup_expired_files_purges_old_blobs_but_keeps_rows(
    client, monkeypatch  # type: ignore[no-untyped-def]
) -> None:
    # `client` fixture wires the fake storage + rebuilds schema per test.
    _ = client
    fake = storage_mod.get_storage()

    async with session_scope() as db:
        user = User(email="retention@example.com", password_hash="x")
        db.add(user)
        await db.flush()
        old_ts = datetime.now(UTC) - timedelta(days=400)
        recent_ts = datetime.now(UTC) - timedelta(days=1)

        async def _write(key: str) -> None:
            await fake.put(key, b"payload", "application/octet-stream")

        old = Conversion(
            user_id=user.id,
            status=ConversionStatus.completed,
            input_filename="old.jpg",
            input_content_type="image/jpeg",
            input_size_bytes=7,
            input_storage_key="users/u/inputs/old",
            output_storage_key="users/u/outputs/old.xlsx",
            ocr_language="es",
            created_at=old_ts,
            updated_at=old_ts,
            completed_at=old_ts,
        )
        recent = Conversion(
            user_id=user.id,
            status=ConversionStatus.completed,
            input_filename="new.jpg",
            input_content_type="image/jpeg",
            input_size_bytes=7,
            input_storage_key="users/u/inputs/new",
            output_storage_key="users/u/outputs/new.xlsx",
            ocr_language="es",
            created_at=recent_ts,
            updated_at=recent_ts,
            completed_at=recent_ts,
        )
        db.add_all([old, recent])
        await db.flush()
        for c in (old, recent):
            await _write(c.input_storage_key)
            await _write(c.output_storage_key)

    from app.workers.tasks import cleanup_expired_files

    result = await cleanup_expired_files({})
    assert result["inputs"] >= 1
    assert result["outputs"] >= 1

    async with session_scope() as db:
        rows = (await db.execute(select(Conversion).order_by(Conversion.created_at))).scalars().all()
        old_row, recent_row = rows[0], rows[1]
        assert old_row.input_storage_key == ""
        assert old_row.output_storage_key is None
        assert recent_row.input_storage_key == "users/u/inputs/new"
        assert recent_row.output_storage_key == "users/u/outputs/new.xlsx"
