from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbDep
from app.core.errors import NotFoundError
from app.core.security import generate_api_key
from app.db.models import ApiKey
from app.schemas.api_keys import ApiKeyCreate, ApiKeyCreatedOut, ApiKeyOut

router = APIRouter(prefix="/api-keys", tags=["api-keys"])


@router.get("", response_model=list[ApiKeyOut])
async def list_api_keys(user: CurrentUser, db: DbDep) -> list[ApiKey]:
    res = await db.execute(
        select(ApiKey).where(ApiKey.user_id == user.id).order_by(ApiKey.created_at.desc())
    )
    return list(res.scalars().all())


@router.post("", response_model=ApiKeyCreatedOut, status_code=status.HTTP_201_CREATED)
async def create_api_key(
    payload: ApiKeyCreate, user: CurrentUser, db: DbDep
) -> ApiKeyCreatedOut:
    full_key, prefix, key_hash = generate_api_key()
    record = ApiKey(
        user_id=user.id,
        name=payload.name,
        key_prefix=prefix,
        key_hash=key_hash,
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)
    return ApiKeyCreatedOut(
        id=record.id,
        name=record.name,
        key_prefix=record.key_prefix,
        last_used_at=record.last_used_at,
        revoked_at=record.revoked_at,
        created_at=record.created_at,
        key=full_key,
    )


@router.delete("/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_api_key(key_id: str, user: CurrentUser, db: DbDep) -> None:
    res = await db.execute(
        select(ApiKey).where(ApiKey.id == key_id, ApiKey.user_id == user.id)
    )
    record = res.scalar_one_or_none()
    if record is None:
        raise NotFoundError("API key no encontrada.")
    if record.revoked_at is None:
        record.revoked_at = datetime.now(timezone.utc)
        await db.commit()
