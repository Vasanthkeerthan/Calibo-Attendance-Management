from datetime import datetime, timedelta, timezone
import secrets
from hashlib import sha256
from threading import Lock
from time import monotonic
from fastapi import Request
from app.config import get_settings
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import set_committed_value

from app.database import get_db
from app.deps import build_user_profile, get_current_user
from app.models import User
from app.schemas import (
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    ResetPasswordRequest,
    TokenResponse,
    UserProfile,
)
from app.security import user_token, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


_dummy = hash_password(secrets.token_urlsafe(32))
_attempts = {}
_lock = Lock()


def throttle(request: Request):
    # Bounded, process-local limit. Do not trust forwarded addresses here.
    now = int(monotonic() // 60)
    key = (request.url.path, request.client.host if request.client else "unknown")
    with _lock:
        if _attempts.get("minute") != now:
            _attempts.clear()
            _attempts["minute"] = now
        if len(_attempts) >= 10000 and key not in _attempts:
            raise HTTPException(429, "Please try again later")
        _attempts[key] = _attempts.get(key, 0) + 1
        limit = 15 if key[0].endswith("/login") else 5
        if _attempts[key] > limit:
            raise HTTPException(429, "Please try again later")


def recovery_delivery():
    # No trusted delivery provider is installed. Only isolated tests override this.
    return None


@router.post("/login", response_model=TokenResponse, dependencies=[Depends(throttle)])
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = (
        db.query(User)
        .filter(
            or_(
                User.email == payload.identifier.strip().lower(),
                User.username == payload.identifier.strip(),
            )
        )
        .first()
    )
    valid = verify_password(payload.password, user.password_hash if user else _dummy)
    if not user or not valid or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email/username or password",
        )
    token = user_token(user)
    return TokenResponse(access_token=token, user=build_user_profile(db, user))


@router.get("/me", response_model=UserProfile)
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return build_user_profile(db, current_user)


@router.post("/change-password", dependencies=[Depends(throttle)])
def change_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    new_hash = hash_password(payload.new_password)
    updated = db.query(User).filter_by(id=current_user.id, password_hash=current_user.password_hash).update(
        {"password_hash": new_hash, "reset_token": None, "reset_token_expires_at": None},
        synchronize_session=False,
    )
    if updated != 1:
        raise HTTPException(401, "Please sign in again")
    # Bind the replacement session to this exact update, even if another change races.
    set_committed_value(current_user, "password_hash", new_hash)
    token = user_token(current_user)
    db.commit()
    return {"message": "Password updated successfully", "access_token": token}


@router.post("/forgot-password", dependencies=[Depends(throttle)])
def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db),
                    deliver=Depends(recovery_delivery)):
    if deliver and get_settings().app_env == "test":
        user = db.query(User).filter_by(email=payload.email.strip().lower(), is_active=True).first()
        if user:
            token = secrets.token_urlsafe(32)
            user.reset_token = sha256(token.encode()).hexdigest()
            user.reset_token_expires_at = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(
                minutes=get_settings().reset_token_expire_minutes)
            db.commit()
            deliver(user.email, token)
    return {"message": "Self-service recovery is unavailable. Contact your academy administrator."}


@router.post("/reset-password", dependencies=[Depends(throttle)])
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db),
                   deliver=Depends(recovery_delivery)):
    if not deliver or get_settings().app_env != "test":
        raise HTTPException(403, "Self-service recovery is unavailable")
    digest = sha256(payload.token.encode()).hexdigest()
    new_hash = hash_password(payload.new_password)
    # Compare and consume atomically so two requests cannot redeem the same token.
    updated = db.query(User).filter(
        User.reset_token == digest, User.is_active.is_(True),
        User.reset_token_expires_at > datetime.now(timezone.utc).replace(tzinfo=None),
    ).update({"password_hash": new_hash, "reset_token": None, "reset_token_expires_at": None},
             synchronize_session=False)
    if updated != 1:
        raise HTTPException(400, "Invalid or expired password reset token")
    db.commit()
    return {"message": "Password has been reset. You can now log in."}
