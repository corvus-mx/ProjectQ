from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Query
from pydantic import BaseModel
from sqlalchemy import func, select

from app.api.deps import AdminUser, DbDep
from app.core.errors import NotFoundError
from app.db.models import Conversion, Plan, User
from app.schemas.conversions import ConversionOut
from app.schemas.users import UserOut

router = APIRouter(prefix="/admin", tags=["admin"])


class UserListOut(BaseModel):
    items: list[UserOut]
    total: int


class ConversionListAdminOut(BaseModel):
    items: list[ConversionOut]
    total: int


class UserUpdate(BaseModel):
    plan: Plan | None = None
    is_active: bool | None = None


@router.get("/users", response_model=UserListOut)
async def list_users(
    _admin: AdminUser,
    db: DbDep,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    q: str | None = Query(None, description="Email contains"),
) -> UserListOut:
    base = select(User)
    if q:
        base = base.where(User.email.ilike(f"%{q.lower()}%"))
    total = (
        await db.execute(select(func.count()).select_from(base.subquery()))
    ).scalar_one()
    res = await db.execute(base.order_by(User.created_at.desc()).limit(limit).offset(offset))
    items = [UserOut.model_validate(u) for u in res.scalars().all()]
    return UserListOut(items=items, total=int(total))


@router.patch("/users/{user_id}", response_model=UserOut)
async def update_user(
    user_id: str, payload: UserUpdate, _admin: AdminUser, db: DbDep
) -> User:
    res = await db.execute(select(User).where(User.id == user_id))
    user = res.scalar_one_or_none()
    if user is None:
        raise NotFoundError("Usuario no encontrado.")
    if payload.plan is not None:
        user.plan = payload.plan
    if payload.is_active is not None:
        user.is_active = payload.is_active
    await db.commit()
    await db.refresh(user)
    return user


@router.get("/conversions", response_model=ConversionListAdminOut)
async def list_all_conversions(
    _admin: AdminUser,
    db: DbDep,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    status: Literal["queued", "processing", "completed", "failed"] | None = None,
) -> ConversionListAdminOut:
    base = select(Conversion)
    if status is not None:
        base = base.where(Conversion.status == status)
    total = (
        await db.execute(select(func.count()).select_from(base.subquery()))
    ).scalar_one()
    res = await db.execute(
        base.order_by(Conversion.created_at.desc()).limit(limit).offset(offset)
    )
    items = [ConversionOut.model_validate(c) for c in res.scalars().all()]
    return ConversionListAdminOut(items=items, total=int(total))
