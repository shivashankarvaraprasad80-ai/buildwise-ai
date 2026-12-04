from datetime import datetime, timedelta, timezone
import smtplib
from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api.v1.auth import clear_password_reset_rate_limit_cache
from app.core.config import get_settings
from app.core.exceptions import AppException
from app.core.security import hash_reset_token
from app.db.session import get_db
from app.main import app
from app.models.user import PasswordResetToken, User
from app.services.email_service import build_password_reset_url


def _get_test_db():
    return next(app.dependency_overrides[get_db]())


def test_forgot_password_unconfigured_and_invalid_email(client: TestClient, monkeypatch):
    clear_password_reset_rate_limit_cache()
    monkeypatch.setenv("SMTP_HOST", "")
    monkeypatch.setenv("SMTP_FROM_EMAIL", "")
    get_settings.cache_clear()

    # Invalid email format rejected with 422
    bad_email = client.post("/api/v1/auth/forgot-password", json={"email": "not-an-email"})
    assert bad_email.status_code == 422

    # Unconfigured SMTP returns clear 503 setup error instead of pretending success
    unconfigured = client.post("/api/v1/auth/forgot-password", json={"email": "user@example.com"})
    assert unconfigured.status_code == 503
    assert unconfigured.json()["code"] == "email_service_unconfigured"


def test_smtp_delivery_failure_rolls_back_token(client: TestClient, monkeypatch):
    clear_password_reset_rate_limit_cache()
    monkeypatch.setenv("SMTP_HOST", "smtp.example.com")
    monkeypatch.setenv("SMTP_PORT", "587")
    monkeypatch.setenv("SMTP_FROM_EMAIL", "no-reply@buildwise.ai")
    monkeypatch.setenv("SMTP_USE_TLS", "true")
    monkeypatch.setenv("SMTP_USE_SSL", "false")
    get_settings.cache_clear()

    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "rollback@example.com",
            "full_name": "Rollback User",
            "password": "OldPassword!1",
            "role": "homeowner",
        },
    )
    assert reg.status_code == 201

    def broken_smtp(*args, **kwargs):
        raise smtplib.SMTPAuthenticationError(535, b"Invalid SMTP credentials")

    monkeypatch.setattr("app.services.email_service.smtplib.SMTP", broken_smtp)

    res = client.post("/api/v1/auth/forgot-password", json={"email": "rollback@example.com"})
    assert res.status_code == 502
    assert res.json()["code"] == "email_delivery_failed"

    db = _get_test_db()
    try:
        tokens = db.scalars(select(PasswordResetToken)).all()
        assert len(tokens) == 0
    finally:
        db.close()


def test_production_https_enforcement(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("FRONTEND_APP_URL", "http://buildwise.example.com")
    get_settings.cache_clear()
    try:
        try:
            build_password_reset_url("sample-token")
            assert False, "Expected AppException for non-HTTPS URL in production"
        except AppException as exc:
            assert exc.status_code == 500
            assert exc.code == "insecure_reset_url_config"

        monkeypatch.setenv("FRONTEND_APP_URL", "https://buildwise.example.com")
        get_settings.cache_clear()
        url = build_password_reset_url("sample-token")
        assert url == "https://buildwise.example.com/reset-password?token=sample-token"
    finally:
        get_settings.cache_clear()


def test_complete_password_reset_security_lifecycle(client: TestClient, monkeypatch):
    clear_password_reset_rate_limit_cache()
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("FRONTEND_APP_URL", "http://localhost:5173")
    monkeypatch.setenv("SMTP_HOST", "smtp.example.com")
    monkeypatch.setenv("SMTP_PORT", "587")
    monkeypatch.setenv("SMTP_USERNAME", "mailer@buildwise.ai")
    monkeypatch.setenv("SMTP_PASSWORD", "secret-smtp-pass")
    monkeypatch.setenv("SMTP_FROM_EMAIL", "no-reply@buildwise.ai")
    monkeypatch.setenv("PASSWORD_RESET_COOLDOWN_SECONDS", "30")
    get_settings.cache_clear()

    # 1. Register user (preserving existing auth flow)
    old_password = "OldPassword!123"
    new_password = "NewStrongPassword!456"
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "recover@example.com",
            "full_name": "Recovery User",
            "password": old_password,
            "role": "architect",
        },
    )
    assert reg.status_code == 201

    sent_emails: list[dict[str, str]] = []

    def capture_email(*, recipient_email: str, recipient_name: str, reset_url: str, expires_minutes: int):
        sent_emails.append(
            {
                "recipient_email": recipient_email,
                "recipient_name": recipient_name,
                "reset_url": reset_url,
                "expires_minutes": str(expires_minutes),
            }
        )

    monkeypatch.setattr("app.api.v1.auth.send_password_reset_email", capture_email)

    # 2. Request reset for unregistered email returns identical generic message without sending email
    unknown_res = client.post("/api/v1/auth/forgot-password", json={"email": "missing@example.com"})
    assert unknown_res.status_code == 200
    assert len(sent_emails) == 0

    # 3. Request reset for registered email sends single-use token & stores ONLY its SHA-256 hash
    ok_res = client.post("/api/v1/auth/forgot-password", json={"email": "recover@example.com"})
    assert ok_res.status_code == 200
    assert ok_res.json()["message"] == unknown_res.json()["message"]
    assert len(sent_emails) == 1

    parsed_url = urlparse(sent_emails[0]["reset_url"])
    raw_token = parse_qs(parsed_url.query)["token"][0]
    assert len(raw_token) >= 32

    # Rapid repeat triggers uniform 429 rate limit
    rate_limited = client.post("/api/v1/auth/forgot-password", json={"email": "recover@example.com"})
    assert rate_limited.status_code == 429

    # Verify DB stores hash only, never plaintext token
    db = _get_test_db()
    try:
        user = db.scalar(select(User).where(User.email == "recover@example.com"))
        assert user is not None
        token_row = db.scalar(select(PasswordResetToken).where(PasswordResetToken.user_id == user.id))
        assert token_row is not None
        assert token_row.token_hash != raw_token
        assert token_row.token_hash == hash_reset_token(raw_token)
        assert token_row.used_at is None
    finally:
        db.close()

    # 4. Validate active token
    val_ok = client.get(f"/api/v1/auth/reset-password/validate?token={raw_token}")
    assert val_ok.status_code == 200
    assert val_ok.json()["valid"] is True

    # 5. Weak / mismatched passwords rejected
    weak_res = client.post(
        "/api/v1/auth/reset-password",
        json={"token": raw_token, "new_password": "weak", "confirm_password": "weak"},
    )
    assert weak_res.status_code == 422

    mismatch_res = client.post(
        "/api/v1/auth/reset-password",
        json={
            "token": raw_token,
            "new_password": new_password,
            "confirm_password": "DifferentPassword!789",
        },
    )
    assert mismatch_res.status_code == 422

    # 6. Expired token rejected on both validate and reset
    db = _get_test_db()
    try:
        token_row = db.scalar(
            select(PasswordResetToken).where(PasswordResetToken.token_hash == hash_reset_token(raw_token))
        )
        original_expiry = token_row.expires_at
        token_row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()
    finally:
        db.close()

    exp_val = client.get(f"/api/v1/auth/reset-password/validate?token={raw_token}")
    assert exp_val.status_code == 400
    exp_reset = client.post(
        "/api/v1/auth/reset-password",
        json={"token": raw_token, "new_password": new_password, "confirm_password": new_password},
    )
    assert exp_reset.status_code == 400

    # Restore future expiry to test successful consumption & reuse prevention
    db = _get_test_db()
    try:
        token_row = db.scalar(
            select(PasswordResetToken).where(PasswordResetToken.token_hash == hash_reset_token(raw_token))
        )
        token_row.expires_at = original_expiry
        db.commit()
    finally:
        db.close()

    # 7. Successful password change
    reset_ok = client.post(
        "/api/v1/auth/reset-password",
        json={"token": raw_token, "new_password": new_password, "confirm_password": new_password},
    )
    assert reset_ok.status_code == 200

    # 8. Reused token rejected on both validate and reset
    reused_val = client.get(f"/api/v1/auth/reset-password/validate?token={raw_token}")
    assert reused_val.status_code == 400
    reused_reset = client.post(
        "/api/v1/auth/reset-password",
        json={"token": raw_token, "new_password": "AnotherPassword!999", "confirm_password": "AnotherPassword!999"},
    )
    assert reused_reset.status_code == 400

    # 9. Old password rejected, new password accepted
    old_login = client.post(
        "/api/v1/auth/login",
        json={"email": "recover@example.com", "password": old_password},
    )
    assert old_login.status_code == 401

    new_login = client.post(
        "/api/v1/auth/login",
        json={"email": "recover@example.com", "password": new_password},
    )
    assert new_login.status_code == 200
    assert new_login.json()["user"]["email"] == "recover@example.com"
