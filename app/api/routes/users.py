from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import CurrentUser, DbDep
from app.db.models import User
from app.schemas.users import UsageOut, UserOut
from app.services.quota import monthly_quota_for, used_this_month

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserOut)
async def me(user: CurrentUser) -> User:
    return user


@router.get("/me/usage", response_model=UsageOut)
async def my_usage(user: CurrentUser, db: DbDep) -> UsageOut:
    used = await used_this_month(db, user.id)
    return UsageOut(
        plan=user.plan,
        used_this_month=used,
        monthly_quota=monthly_quota_for(user.plan),
    )
