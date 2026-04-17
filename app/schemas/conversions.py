from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.db.models import ConversionStatus


class ConversionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    status: ConversionStatus
    input_filename: str
    input_size_bytes: int
    ocr_language: str
    tables_detected: int | None
    processing_ms: int | None
    error_message: str | None
    created_at: datetime
    completed_at: datetime | None


class ConversionListOut(BaseModel):
    items: list[ConversionOut]
    total: int
