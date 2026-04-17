from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from app.core.config import get_settings

_ph = PasswordHasher()


def hash_password(password: str) -> str:
    return _ph.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _ph.verify(password_hash, password)
    except VerifyMismatchError:
        return False


def create_access_token(subject: str, extra: dict[str, Any] | None = None) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": subject,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.jwt_access_ttl_minutes)).timestamp()),
        "type": "access",
    }
    if extra:
        payload.update(extra)
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_token(token: str) -> dict[str, Any]:
    settings = get_settings()
    return jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])


API_KEY_PREFIX = "tsk"


def generate_api_key() -> tuple[str, str, str]:
    """Returns (full_key, key_prefix_for_display, key_hash_for_storage)."""
    random_part = secrets.token_urlsafe(32)
    full_key = f"{API_KEY_PREFIX}_{random_part}"
    display_prefix = full_key[: len(API_KEY_PREFIX) + 1 + 8]
    key_hash = hashlib.sha256(full_key.encode()).hexdigest()
    return full_key, display_prefix, key_hash


def hash_api_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def api_keys_match(key_a_hash: str, key_b_hash: str) -> bool:
    return hmac.compare_digest(key_a_hash, key_b_hash)
