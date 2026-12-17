"""Secure 6-digit OTP generation, hashing, cooldown, expiry, and attempt-limit enforcement."""
from __future__ import annotations

import secrets
from datetime import timedelta

from flask import current_app
from werkzeug.security import check_password_hash, generate_password_hash

from database import db
from models.user import OTPVerification, User, utcnow
from services.email_service import send_otp_email


def generate_six_digit_code() -> str:
    """Return cryptographically secure 6-digit numeric OTP string."""
    return f"{secrets.randbelow(900000) + 100000}"


def issue_otp(user: User, purpose: str = "register") -> dict:
    """Create and send a fresh OTP, enforcing resend cooldown if an active OTP exists."""
    now = utcnow()
    cooldown = int(current_app.config.get("OTP_RESEND_COOLDOWN_SECONDS", 60))
    expiry_minutes = int(current_app.config.get("OTP_EXPIRY_MINUTES", 10))
    max_attempts = int(current_app.config.get("OTP_MAX_ATTEMPTS", 5))

    latest = (
        OTPVerification.query.filter_by(user_id=user.id, purpose=purpose, used_at=None)
        .order_by(OTPVerification.created_at.desc())
        .first()
    )
    if latest and latest.last_sent_at:
        elapsed = (now - latest.last_sent_at).total_seconds()
        if elapsed < cooldown:
            wait_sec = max(1, int(cooldown - elapsed))
            return {
                "ok": False,
                "cooldown_remaining": wait_sec,
                "message": f"Please wait {wait_sec}s before requesting a new code.",
            }

    # Invalidate previous unused OTPs for this user & purpose
    OTPVerification.query.filter_by(user_id=user.id, purpose=purpose, used_at=None).update(
        {"used_at": now}
    )

    raw_code = generate_six_digit_code()
    record = OTPVerification(
        user_id=user.id,
        email=user.email,
        purpose=purpose,
        code_hash=generate_password_hash(raw_code),
        expires_at=now + timedelta(minutes=expiry_minutes),
        attempts=0,
        max_attempts=max_attempts,
        resend_count=(latest.resend_count + 1) if latest else 0,
        last_sent_at=now,
    )
    db.session.add(record)
    db.session.commit()

    delivery = send_otp_email(user.email, user.full_name, raw_code, purpose=purpose)
    result = {
        "ok": True,
        "delivery": delivery,
        "expires_minutes": expiry_minutes,
        "cooldown_seconds": cooldown,
    }
    # Only expose dev_preview_code in non-production local/testing when SMTP is unconfigured
    if not delivery.get("sent") and delivery.get("mode") == "unconfigured" and (
        current_app.config.get("TESTING") or not current_app.config.get("SESSION_COOKIE_SECURE")
    ):
        result["dev_preview_code"] = raw_code
    return result


def verify_otp(email: str, submitted_code: str, purpose: str = "register") -> dict:
    """Verify submitted 6-digit OTP with expiry and attempt-limit enforcement."""
    clean_email = (email or "").strip().lower()
    clean_code = (submitted_code or "").strip()
    if len(clean_code) != 6 or not clean_code.isdigit():
        return {"ok": False, "error": "Please enter a valid 6-digit numeric code."}

    user = User.query.filter_by(email=clean_email).first()
    if not user:
        return {"ok": False, "error": "No account found for that email address."}

    otp = (
        OTPVerification.query.filter_by(user_id=user.id, purpose=purpose, used_at=None)
        .order_by(OTPVerification.created_at.desc())
        .first()
    )
    if not otp:
        return {"ok": False, "error": "No active verification code found. Please request a new code."}

    now = utcnow()
    if now > otp.expires_at:
        return {"ok": False, "error": "Your verification code has expired. Please request a new one."}

    if otp.attempts >= otp.max_attempts:
        return {
            "ok": False,
            "error": "Maximum verification attempts exceeded. Please request a fresh OTP code.",
        }

    if not check_password_hash(otp.code_hash, clean_code):
        otp.attempts += 1
        db.session.commit()
        remaining = max(0, otp.max_attempts - otp.attempts)
        return {
            "ok": False,
            "error": f"Invalid OTP code. {remaining} attempt(s) remaining.",
        }

    otp.used_at = now
    if purpose == "register":
        user.is_verified = True
    db.session.commit()
    return {"ok": True, "user": user}
