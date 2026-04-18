from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr

from app.db.models import Plan


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: EmailStr
    full_name: str | None
    plan: Plan
    is_active: bool
    is_admin: bool = False
    created_at: datetime


class UsageOut(BaseModel):
    plan: Plan
    used_this_month: int
    monthly_quota: int | None
