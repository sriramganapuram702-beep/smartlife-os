"""Real Email delivery service supporting SMTP (TLS/SSL) and Resend API."""
from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage

import requests
from flask import current_app

logger = logging.getLogger(__name__)


def send_otp_email(recipient_email: str, full_name: str, otp_code: str, purpose: str = "register") -> dict:
    """
    Send a 6-digit OTP email using configured SMTP or Resend credentials.
    Returns structured status so callers never pretend delivery succeeded when unconfigured.
    """
    subject = (
        "SmartLife OS — Verify Your Email Address"
        if purpose == "register"
        else "SmartLife OS — Password Reset Verification Code"
    )
    action_label = "complete your SmartLife OS registration" if purpose == "register" else "reset your password"
    html_body = f"""
    <div style="font-family:Inter,Arial,sans-serif;max-width:520px;margin:0 auto;padding:24px;border:1px solid #e2e8f0;border-radius:16px;background:#ffffff;">
      <div style="font-size:20px;font-weight:700;color:#4f46e5;margin-bottom:8px;">SmartLife OS</div>
      <p style="color:#334155;font-size:15px;">Hello {full_name},</p>
      <p style="color:#475569;font-size:14px;">Use the 6-digit verification code below to {action_label}. This code expires in <strong>10 minutes</strong>.</p>
      <div style="margin:24px 0;padding:18px;text-align:center;background:#f8fafc;border-radius:12px;border:1px dashed #cbd5e1;">
        <span style="font-size:32px;font-weight:800;letter-spacing:8px;color:#0f172a;">{otp_code}</span>
      </div>
      <p style="color:#64748b;font-size:12px;">If you did not request this code, you can safely ignore this message.</p>
    </div>
    """
    text_body = (
        f"Hello {full_name},\n\n"
        f"Your SmartLife OS verification code is: {otp_code}\n"
        f"It expires in 10 minutes. Use it to {action_label}.\n"
    )

    smtp_email = current_app.config.get("SMTP_EMAIL", "").strip()
    smtp_password = current_app.config.get("SMTP_PASSWORD", "").strip()
    smtp_host = current_app.config.get("SMTP_HOST", "smtp.gmail.com").strip()
    smtp_port = int(current_app.config.get("SMTP_PORT", 587))
    use_tls = bool(current_app.config.get("SMTP_USE_TLS", True))
    from_name = current_app.config.get("MAIL_FROM_NAME", "SmartLife OS")
    resend_key = current_app.config.get("RESEND_API_KEY", "").strip()

    if smtp_email and smtp_password:
        try:
            msg = EmailMessage()
            msg["Subject"] = subject
            msg["From"] = f"{from_name} <{smtp_email}>"
            msg["To"] = recipient_email
            msg.set_content(text_body)
            msg.add_alternative(html_body, subtype="html")

            if smtp_port == 465:
                with smtplib.SMTP_SSL(smtp_host, smtp_port, timeout=15) as server:
                    server.login(smtp_email, smtp_password)
                    server.send_message(msg)
            else:
                with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as server:
                    if use_tls:
                        server.starttls()
                    server.login(smtp_email, smtp_password)
                    server.send_message(msg)

            return {"sent": True, "mode": "smtp", "detail": f"OTP sent via SMTP to {recipient_email}"}
        except Exception as exc:
            logger.exception("SMTP delivery failed: %s", exc)
            return {"sent": False, "mode": "smtp_error", "detail": str(exc)}

    if resend_key:
        try:
            resp = requests.post(
                "https://api.resend.com/emails",
                headers={"Authorization": f"Bearer {resend_key}", "Content-Type": "application/json"},
                json={
                    "from": f"{from_name} <onboarding@resend.dev>",
                    "to": [recipient_email],
                    "subject": subject,
                    "html": html_body,
                    "text": text_body,
                },
                timeout=12,
            )
            if resp.status_code in (200, 201):
                return {"sent": True, "mode": "resend", "detail": f"OTP sent via Resend to {recipient_email}"}
            return {"sent": False, "mode": "resend_error", "detail": resp.text}
        except Exception as exc:
            logger.exception("Resend delivery failed: %s", exc)
            return {"sent": False, "mode": "resend_error", "detail": str(exc)}

    # Unconfigured fallback: never claim real email was sent; log safely in dev/test only
    if current_app.config.get("TESTING") or current_app.debug or not current_app.config.get("SESSION_COOKIE_SECURE"):
        logger.warning("SMTP not configured; local dev OTP for %s (%s): %s", recipient_email, purpose, otp_code)
    return {
        "sent": False,
        "mode": "unconfigured",
        "detail": "SMTP_EMAIL / SMTP_PASSWORD not configured in environment variables.",
    }
