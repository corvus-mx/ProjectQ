from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import QuotaExceededError
from app.db.models import Conversion, Plan, User


def _month_start(now: datetime | None = None) -> datetime:
    now = now or datetime.now(timezone.utc)
    return datetime(now.year, now.month, 1, tzinfo=timezone.utc)


def monthly_quota_for(plan: Plan) -> int | None:
    s = get_settings()
    return {
        Plan.free: s.free_plan_monthly_quota,
        Plan.pro: s.pro_plan_monthly_quota,
        Plan.enterprise: None,
    }[plan]


async def used_this_month(db: AsyncSession, user_id: str) -> int:
    stmt = (
        select(func.count())
        .select_from(Conversion)
        .where(
            Conversion.user_id == user_id,
            Conversion.created_at >= _month_start(),
        )
    )
    return int((await db.execute(stmt)).scalar_one())


async def assert_within_quota(db: AsyncSession, user: User) -> None:
    limit = monthly_quota_for(user.plan)
    if limit is None:
        return
    used = await used_this_month(db, user.id)
    if used >= limit:
        raise QuotaExceededError(
            f"Cuota mensual agotada ({used}/{limit}) para plan {user.plan.value}.",
            code="quota_exceeded",
        )
