from __future__ import annotations

from fastapi import APIRouter, status
from sqlalchemy import select

from app.api.deps import DbDep, SettingsDep
from app.core.errors import AuthError, ConflictError
from app.core.security import create_access_token, hash_password, verify_password
from app.db.models import User
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest, db: DbDep, settings: SettingsDep) -> TokenResponse:
    existing = await db.execute(select(User).where(User.email == payload.email.lower()))
    if existing.scalar_one_or_none() is not None:
        raise ConflictError("Ese email ya está registrado.", code="email_taken")

    user = User(
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
        full_name=payload.full_name,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    token = create_access_token(subject=user.id)
    return TokenResponse(access_token=token, expires_in=settings.jwt_access_ttl_minutes * 60)


@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest, db: DbDep, settings: SettingsDep) -> TokenResponse:
    res = await db.execute(select(User).where(User.email == payload.email.lower()))
    user = res.scalar_one_or_none()
    if user is None or not verify_password(payload.password, user.password_hash):
        raise AuthError("Credenciales inválidas.", code="invalid_credentials")
    if not user.is_active:
        raise AuthError("Cuenta desactivada.", code="inactive_user")

    token = create_access_token(subject=user.id)
    return TokenResponse(access_token=token, expires_in=settings.jwt_access_ttl_minutes * 60)
