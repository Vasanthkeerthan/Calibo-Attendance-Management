import hmac
from fastapi import HTTPException
from datetime import datetime, timedelta, timezone
from typing import Any
import bcrypt
from jose import JWTError, jwt

from app.config import get_settings


def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    if len(password.encode()) > 72:
        raise HTTPException(422, "Password exceeds 72 bytes")
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against its bcrypt hash."""
    if len(plain_password.encode()) > 72:
        return False
    return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))


def create_access_token(subject: dict[str, Any], expires_minutes: int | None = None) -> str:
    """Generate a signed JWT access token."""
    settings = get_settings()
    expire_delta = timedelta(minutes=expires_minutes or settings.access_token_expire_minutes)
    payload = {
        **subject,
        "exp": datetime.now(timezone.utc) + expire_delta,
        "iat": datetime.now(timezone.utc),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict[str, Any] | None:
    """Decode and validate a JWT access token."""
    settings = get_settings()
    try:
        return jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm],
                          options={"require_exp": True, "require_iat": True})
    except (JWTError, ValueError, TypeError, OverflowError):
        return None


def session_stamp(password_hash: str) -> str:
    return hmac.digest(get_settings().jwt_secret_key.encode(),
                       b"session-v1:" + password_hash.encode(), "sha256").hex()


def user_token(user) -> str:
    return create_access_token({"user_id": user.id, "role": user.role,
                                "stamp": session_stamp(user.password_hash)})
