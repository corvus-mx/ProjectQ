from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated

import jwt
from arq import create_pool
from arq.connections import ArqRedis, RedisSettings
from fastapi import Depends, Header, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.errors import AuthError
from app.core.security import decode_token, hash_api_key
from app.db.models import ApiKey, User
from app.db.session import get_db


async def settings_dep() -> Settings:
    return get_settings()


SettingsDep = Annotated[Settings, Depends(settings_dep)]
DbDep = Annotated[AsyncSession, Depends(get_db)]


async def _user_from_bearer(token: str, db: AsyncSession) -> User:
    try:
        payload = decode_token(token)
    except jwt.ExpiredSignatureError:
        raise AuthError("Token expirado.", code="token_expired")
    except jwt.InvalidTokenError:
        raise AuthError("Token inválido.", code="invalid_token")
    if payload.get("type") != "access":
        raise AuthError("Tipo de token inválido.", code="invalid_token")
    user_id = payload.get("sub")
    if not isinstance(user_id, str):
        raise AuthError("Token mal formado.", code="invalid_token")
    res = await db.execute(select(User).where(User.id == user_id))
    user = res.scalar_one_or_none()
    if user is None or not user.is_active:
        raise AuthError("Usuario no encontrado o inactivo.", code="invalid_token")
    return user


async def _user_from_api_key(key: str, db: AsyncSession) -> User:
    key_hash = hash_api_key(key)
    stmt = (
        select(ApiKey, User)
        .join(User, ApiKey.user_id == User.id)
        .where(ApiKey.key_hash == key_hash)
    )
    res = await db.execute(stmt)
    row = res.first()
    if row is None:
        raise AuthError("API key inválida.", code="invalid_api_key")
    api_key, user = row
    if api_key.revoked_at is not None:
        raise AuthError("API key revocada.", code="revoked_api_key")
    if not user.is_active:
        raise AuthError("Usuario inactivo.", code="inactive_user")
    api_key.last_used_at = datetime.now(UTC)
    await db.flush()
    return user


async def get_current_user(
    db: DbDep,
    authorization: Annotated[str | None, Header()] = None,
    x_api_key: Annotated[str | None, Header(alias="X-API-Key")] = None,
) -> User:
    if x_api_key:
        return await _user_from_api_key(x_api_key.strip(), db)
    if authorization:
        parts = authorization.split(" ", 1)
        if len(parts) == 2 and parts[0].lower() == "bearer":
            return await _user_from_bearer(parts[1].strip(), db)
    raise AuthError("No autenticado.", code="not_authenticated")


CurrentUser = Annotated[User, Depends(get_current_user)]


async def get_admin_user(user: CurrentUser) -> User:
    if not user.is_admin:
        from app.core.errors import PermissionDeniedError

        raise PermissionDeniedError("Se requiere rol admin.", code="admin_required")
    return user


AdminUser = Annotated[User, Depends(get_admin_user)]


async def get_arq(request: Request) -> ArqRedis:
    pool: ArqRedis | None = getattr(request.app.state, "arq", None)
    if pool is None:
        settings = get_settings()
        pool = await create_pool(RedisSettings.from_dsn(settings.redis_url))
        request.app.state.arq = pool
    return pool


ArqDep = Annotated[ArqRedis, Depends(get_arq)]
