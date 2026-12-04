from email.message import EmailMessage
import html
import logging
import smtplib
import ssl
from urllib.parse import urlencode, urlparse

from app.core.config import get_settings
from app.core.exceptions import AppException

logger = logging.getLogger(__name__)


def build_password_reset_url(raw_token: str) -> str:
    """Build the frontend reset-password URL, enforcing HTTPS in production."""
    settings = get_settings()
    base = settings.FRONTEND_APP_URL.strip().rstrip("/")
    parsed = urlparse(base)

    if settings.APP_ENV.lower() == "production" and parsed.scheme != "https":
        raise AppException(
            status_code=500,
            detail="FRONTEND_APP_URL must use https:// in production for secure password reset links.",
            code="insecure_reset_url_config",
        )

    query = urlencode({"token": raw_token})
    return f"{base}/reset-password?{query}"


def send_password_reset_email(
    *,
    recipient_email: str,
    recipient_name: str,
    reset_url: str,
    expires_minutes: int,
) -> None:
    """Send a password reset email over configured SMTP. Never logs tokens or credentials."""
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

    msg = EmailMessage()
    sender_name = settings.SMTP_FROM_NAME.strip() or "BuildWise AI"
    msg["Subject"] = "BuildWise AI — Password Reset Request"
    msg["From"] = f"{sender_name} <{settings.SMTP_FROM_EMAIL.strip()}>"
    msg["To"] = recipient_email

    display_name = recipient_name.strip() or "BuildWise AI User"
    escaped_name = html.escape(display_name)
    escaped_url = html.escape(reset_url)
    text_body = (
        f"Hello {display_name},\n\n"
        "We received a request to reset your BuildWise AI password.\n"
        f"Use this single-use link within {expires_minutes} minutes to choose a new password:\n\n"
        f"{reset_url}\n\n"
        "If you did not request a password reset, you can safely ignore this message.\n"
    )
    html_body = f"""\
<!DOCTYPE html>
<html lang="en">
  <body style="font-family: Arial, sans-serif; color: #0f172a; line-height: 1.5; background: #f8fafc; padding: 24px;">
    <div style="max-width: 520px; margin: 0 auto; background: #ffffff; border: 1px solid #e2e8f0; border-radius: 12px; padding: 28px;">
      <h2 style="margin: 0 0 12px; color: #0f172a;">Reset Your BuildWise AI Password</h2>
      <p style="margin: 0 0 16px;">Hello {escaped_name},</p>
      <p style="margin: 0 0 20px;">
        We received a request to reset your BuildWise AI account password. Click the button below within
        <strong>{expires_minutes} minutes</strong> to set a new password (this link works once):
      </p>
      <p style="margin: 0 0 24px;">
        <a href="{escaped_url}" style="display: inline-block; background: #f97316; color: #ffffff; text-decoration: none; font-weight: 600; padding: 12px 22px; border-radius: 8px;">
          Reset Password
        </a>
      </p>
      <p style="margin: 0 0 12px; font-size: 13px; color: #475569;">
        If the button does not work, copy and paste this URL into your browser:<br />
        <a href="{escaped_url}" style="color: #ea580c; word-break: break-all;">{escaped_url}</a>
      </p>
      <hr style="border: none; border-top: 1px solid #e2e8f0; margin: 20px 0;" />
      <p style="margin: 0; font-size: 12px; color: #64748b;">
        If you did not request a password reset, no changes were made and you can safely ignore this email.
      </p>
    </div>
  </body>
</html>
"""
    msg.set_content(text_body)
    msg.add_alternative(html_body, subtype="html")

    smtp_host = settings.SMTP_HOST.strip()
    smtp_port = settings.SMTP_PORT
    tls_context = ssl.create_default_context()

    try:
        if settings.SMTP_USE_SSL:
            with smtplib.SMTP_SSL(smtp_host, smtp_port, timeout=15, context=tls_context) as server:
                if settings.SMTP_USERNAME.strip():
                    server.login(settings.SMTP_USERNAME.strip(), settings.SMTP_PASSWORD)
                server.send_message(msg)
        else:
            with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as server:
                if settings.SMTP_USE_TLS:
                    server.starttls(context=tls_context)
                if settings.SMTP_USERNAME.strip():
                    server.login(settings.SMTP_USERNAME.strip(), settings.SMTP_PASSWORD)
                server.send_message(msg)
    except (smtplib.SMTPException, OSError, ssl.SSLError) as exc:
        logger.warning("Password reset SMTP delivery failed (%s)", exc.__class__.__name__)
        raise AppException(
            status_code=502,
            detail=(
                "Unable to send password reset email right now. "
                "Verify SMTP_HOST, SMTP_PORT, SMTP_USERNAME, SMTP_PASSWORD, and SMTP_FROM_EMAIL in backend/.env."
            ),
            code="email_delivery_failed",
        ) from exc
