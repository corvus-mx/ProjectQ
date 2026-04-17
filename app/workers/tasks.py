from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select

from app.core.logging import get_logger
from app.db.models import Conversion, ConversionStatus
from app.db.session import session_scope
from app.services.extraction import extract_to_xlsx
from app.services.storage import get_storage, new_storage_key

log = get_logger(__name__)


async def process_conversion(_ctx: dict[str, Any], conversion_id: str) -> None:
    async with session_scope() as db:
        res = await db.execute(select(Conversion).where(Conversion.id == conversion_id))
        conv = res.scalar_one_or_none()
        if conv is None:
            log.error("conversion_not_found", conversion_id=conversion_id)
            return
        conv.status = ConversionStatus.processing
        await db.flush()
        user_id = conv.user_id
        input_key = conv.input_storage_key
        lang = conv.ocr_language
        filename = conv.input_filename

    storage = get_storage()
    started = time.monotonic()
    try:
        image_bytes = await storage.get(input_key)
        result = extract_to_xlsx(image_bytes, lang=lang)
        output_key = new_storage_key(f"users/{user_id}/outputs", f"{filename}.xlsx")
        await storage.put(
            output_key,
            result.xlsx_bytes,
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        elapsed_ms = int((time.monotonic() - started) * 1000)

        async with session_scope() as db:
            res = await db.execute(select(Conversion).where(Conversion.id == conversion_id))
            conv = res.scalar_one()
            conv.status = ConversionStatus.completed
            conv.output_storage_key = output_key
            conv.tables_detected = result.tables_detected
            conv.processing_ms = elapsed_ms
            conv.completed_at = datetime.now(timezone.utc)

        log.info(
            "conversion_completed",
            conversion_id=conversion_id,
            ms=elapsed_ms,
            tables=result.tables_detected,
        )
    except Exception as exc:
        log.exception("conversion_failed", conversion_id=conversion_id, error=str(exc))
        async with session_scope() as db:
            res = await db.execute(select(Conversion).where(Conversion.id == conversion_id))
            conv = res.scalar_one()
            conv.status = ConversionStatus.failed
            conv.error_message = str(exc)[:2000]
            conv.completed_at = datetime.now(timezone.utc)
