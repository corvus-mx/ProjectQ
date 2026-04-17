from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, File, Form, Query, Response, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select

from app.api.deps import ArqDep, CurrentUser, DbDep, SettingsDep
from app.core.errors import NotFoundError, ValidationError
from app.db.models import Conversion, ConversionStatus
from app.schemas.conversions import ConversionListOut, ConversionOut
from app.services.quota import assert_within_quota
from app.services.storage import get_storage, new_storage_key

router = APIRouter(prefix="/conversions", tags=["conversions"])

ALLOWED_MIME = {"image/jpeg", "image/png", "image/webp", "image/bmp", "image/tiff"}


@router.post("", response_model=ConversionOut, status_code=status.HTTP_202_ACCEPTED)
async def create_conversion(
    user: CurrentUser,
    db: DbDep,
    arq: ArqDep,
    settings: SettingsDep,
    file: Annotated[UploadFile, File(description="Imagen de la tabla (JPG/PNG/WEBP/BMP/TIFF).")],
    lang: Annotated[str, Form()] = "es",
) -> Conversion:
    await assert_within_quota(db, user)

    if file.content_type not in ALLOWED_MIME:
        raise ValidationError(
            f"Formato no soportado: {file.content_type}. Usa JPG, PNG, WEBP, BMP o TIFF.",
        )

    data = await file.read()
    if not data:
        raise ValidationError("Archivo vacío.")
    if len(data) > settings.max_upload_bytes:
        raise ValidationError(
            f"Archivo demasiado grande ({len(data)} > {settings.max_upload_bytes} bytes)."
        )
    if lang not in {"es", "en", "pt", "fr", "de", "it"}:
        raise ValidationError(f"Idioma no soportado: {lang}.")

    storage = get_storage()
    input_key = new_storage_key(f"users/{user.id}/inputs", file.filename or "upload")
    await storage.put(input_key, data, file.content_type)

    conv = Conversion(
        user_id=user.id,
        status=ConversionStatus.queued,
        input_filename=file.filename or "upload",
        input_content_type=file.content_type,
        input_size_bytes=len(data),
        input_storage_key=input_key,
        ocr_language=lang,
    )
    db.add(conv)
    await db.commit()
    await db.refresh(conv)

    await arq.enqueue_job("process_conversion", conv.id)
    return conv


@router.get("", response_model=ConversionListOut)
async def list_conversions(
    user: CurrentUser,
    db: DbDep,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> ConversionListOut:
    total = (
        await db.execute(
            select(func.count()).select_from(Conversion).where(Conversion.user_id == user.id)
        )
    ).scalar_one()
    res = await db.execute(
        select(Conversion)
        .where(Conversion.user_id == user.id)
        .order_by(Conversion.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    items = [ConversionOut.model_validate(row) for row in res.scalars().all()]
    return ConversionListOut(items=items, total=int(total))


async def _load(db, user, conversion_id: str) -> Conversion:  # type: ignore[no-untyped-def]
    res = await db.execute(
        select(Conversion).where(
            Conversion.id == conversion_id, Conversion.user_id == user.id
        )
    )
    conv = res.scalar_one_or_none()
    if conv is None:
        raise NotFoundError("Conversión no encontrada.")
    return conv


@router.get("/{conversion_id}", response_model=ConversionOut)
async def get_conversion(conversion_id: str, user: CurrentUser, db: DbDep) -> Conversion:
    return await _load(db, user, conversion_id)


@router.get("/{conversion_id}/download")
async def download_conversion(conversion_id: str, user: CurrentUser, db: DbDep) -> Response:
    conv = await _load(db, user, conversion_id)
    if conv.status != ConversionStatus.completed or not conv.output_storage_key:
        raise ValidationError(
            f"Conversión no está lista (estado={conv.status.value}).",
            code="not_ready",
        )
    storage = get_storage()
    presigned = await storage.presigned_url(conv.output_storage_key)
    if presigned:
        return Response(status_code=307, headers={"Location": presigned})

    data = await storage.get(conv.output_storage_key)
    filename = f"{conv.input_filename.rsplit('.', 1)[0]}.xlsx"

    def _iter() -> bytes:
        yield data

    return StreamingResponse(
        _iter(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
