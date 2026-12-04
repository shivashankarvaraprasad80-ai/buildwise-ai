from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from collections import defaultdict
from datetime import datetime, timedelta, timezone
import math
from threading import Lock
import time

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.exceptions import AppException
from app.core.security import create_access_token, hash_password, verify_password
from app.core.security import (
    create_access_token,
    generate_password_reset_token,
    hash_password,
    hash_reset_token,
    verify_password,
)
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import TokenResponse, UserLogin, UserRegister, UserResponse
from app.models.user import PasswordResetToken, User
from app.schemas.auth import (
    ForgotPasswordRequest,
    MessageResponse,
    ResetPasswordConfirm,
    TokenResponse,
    UserLogin,
    UserRegister,
    UserResponse,
    ValidateResetTokenResponse,
)
from app.services.email_service import build_password_reset_url, send_password_reset_email

router = APIRouter(prefix="/auth", tags=["Authentication"])

_reset_attempts_lock = Lock()
_reset_attempts_by_key: dict[str, list[float]] = defaultdict(list)


def clear_password_reset_rate_limit_cache() -> None:
    """Reset in-memory rate-limit counters (used in automated tests)."""
    with _reset_attempts_lock:
        _reset_attempts_by_key.clear()


def _as_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def _enforce_reset_rate_limit(normalized_email: str, client_host: str) -> None:
    settings = get_settings()
    cooldown = settings.PASSWORD_RESET_COOLDOWN_SECONDS
    window_seconds = settings.PASSWORD_RESET_WINDOW_MINUTES * 60
    max_requests = settings.PASSWORD_RESET_MAX_REQUESTS_WINDOW
    now = time.monotonic()

    email_key = f"email:{normalized_email}"
    ip_key = f"ip:{client_host or 'unknown'}"

    with _reset_attempts_lock:
        for key, limit in ((email_key, max_requests), (ip_key, max_requests * 2)):
            recent = [ts for ts in _reset_attempts_by_key[key] if now - ts < window_seconds]
            _reset_attempts_by_key[key] = recent
            if key == email_key and recent and (now - recent[-1]) < cooldown:
                raise AppException(
                    status_code=429,
                    detail="Please wait before requesting another password reset email.",
                    code="rate_limit_exceeded",
                )
            if len(recent) >= limit:
                raise AppException(
                    status_code=429,
                    detail="Too many password reset requests. Please try again later.",
                    code="rate_limit_exceeded",
                )

        _reset_attempts_by_key[email_key].append(now)
        _reset_attempts_by_key[ip_key].append(now)


def _lookup_valid_reset_token(db: Session, raw_token: str) -> tuple[PasswordResetToken, User]:
    token_digest = hash_reset_token(raw_token.strip())
    record = db.scalar(
        select(PasswordResetToken).where(PasswordResetToken.token_hash == token_digest)
    )
    now = datetime.now(timezone.utc)
    if not record or record.used_at is not None or _as_utc(record.expires_at) <= now:
        raise AppException(
            status_code=400,
            detail="This password reset link is invalid or has expired.",
            code="invalid_or_expired_token",
        )

    user = db.get(User, record.user_id)
    if not user or not user.is_active:
        raise AppException(
            status_code=400,
            detail="This password reset link is invalid or has expired.",
            code="invalid_or_expired_token",
        )
    return record, user


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: UserRegister, db: Session = Depends(get_db)) -> TokenResponse:
    existing = db.scalar(select(User).where(User.email == payload.email.lower()))
    if existing:
        raise AppException(
            status_code=409,
            detail="An account with this email already exists.",
            code="email_already_registered",
        )

    user = User(
        email=payload.email.lower(),
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        role=payload.role,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(str(user.id), {"role": user.role})
    return TokenResponse(access_token=token, user=UserResponse.model_validate(user))


@router.post("/login", response_model=TokenResponse)
def login(payload: UserLogin, db: Session = Depends(get_db)) -> TokenResponse:
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if not user or not verify_password(payload.password, user.hashed_password):
        raise AppException(
            status_code=401,
            detail="Invalid email or password.",
            code="invalid_credentials",
        )
    if not user.is_active:
        raise AppException(status_code=403, detail="Account is disabled.", code="inactive_account")

    token = create_access_token(str(user.id), {"role": user.role})
    return TokenResponse(access_token=token, user=UserResponse.model_validate(user))


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse.model_validate(current_user)


@router.post("/forgot-password", response_model=MessageResponse)
def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> MessageResponse:
    settings = get_settings()
    if not settings.is_smtp_configured:
        raise AppException(
            status_code=503,
            detail=(
                "Password reset email delivery is not configured on this server. "
                "Configure SMTP_HOST, SMTP_PORT, SMTP_USERNAME, SMTP_PASSWORD, "
                "SMTP_FROM_EMAIL, and FRONTEND_APP_URL in backend/.env."
            ),
            code="email_service_unconfigured",
        )

    normalized_email = payload.email.lower().strip()
    client_host = request.client.host if request.client else "unknown"
    _enforce_reset_rate_limit(normalized_email, client_host)

    user = db.scalar(select(User).where(User.email == normalized_email))
    if user and user.is_active:
        now = datetime.now(timezone.utc)
        db.execute(
            update(PasswordResetToken)
            .where(
                PasswordResetToken.user_id == user.id,
                PasswordResetToken.used_at.is_(None),
            )
            .values(used_at=now)
        )

        raw_token = generate_password_reset_token()
        expires_minutes = settings.PASSWORD_RESET_EXPIRE_MINUTES
        token_record = PasswordResetToken(
            user_id=user.id,
            token_hash=hash_reset_token(raw_token),
            expires_at=now + timedelta(minutes=expires_minutes),
        )
        db.add(token_record)
        db.flush()

        try:
            reset_url = build_password_reset_url(raw_token)
            send_password_reset_email(
                recipient_email=user.email,
                recipient_name=user.full_name,
                reset_url=reset_url,
                expires_minutes=expires_minutes,
            )
            db.commit()
        except Exception:
            db.rollback()
            raise

    return MessageResponse(
        message="If an account with that email exists, a password reset link has been sent to your email."
    )


@router.get("/reset-password/validate", response_model=ValidateResetTokenResponse)
def validate_reset_token(
    token: str = Query(..., min_length=1, max_length=256),
    db: Session = Depends(get_db),
) -> ValidateResetTokenResponse:
    record, _user = _lookup_valid_reset_token(db, token)
    remaining_seconds = max(0.0, (_as_utc(record.expires_at) - datetime.now(timezone.utc)).total_seconds())
    return ValidateResetTokenResponse(
        valid=True,
        message="Reset token verified. You may now create a new password.",
        expires_in_minutes=max(1, math.ceil(remaining_seconds / 60)),
    )


@router.post("/reset-password", response_model=MessageResponse)
def reset_password(
    payload: ResetPasswordConfirm,
    db: Session = Depends(get_db),
) -> MessageResponse:
    record, user = _lookup_valid_reset_token(db, payload.token)
    now = datetime.now(timezone.utc)

    user.hashed_password = hash_password(payload.new_password)
    record.used_at = now

    db.execute(
        update(PasswordResetToken)
        .where(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.id != record.id,
            PasswordResetToken.used_at.is_(None),
        )
        .values(used_at=now)
    )
    db.commit()

    return MessageResponse(message="Password updated successfully. Please sign in with your new password.")
