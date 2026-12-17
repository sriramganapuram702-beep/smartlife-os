"""Configuration settings for SmartLife OS."""
from __future__ import annotations

import os
from datetime import timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def _resolve_db_url() -> str | None:
    for key in ("DATABASE_URL_POOLED", "DATABASE_URL", "POSTGRES_URL"):
        val = os.environ.get(key)
        if val and val.strip():
            return val.strip()
    return None


def _normalize_database_url(raw_url: str | None) -> str:
    """Normalize Postgres URLs for SQLAlchemy 2 + psycopg3 and provide safe SQLite fallback."""
    if raw_url:
        url = raw_url.strip()
        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql+psycopg://", 1)
        elif url.startswith("postgresql://") and "+psycopg" not in url:
            url = url.replace("postgresql://", "postgresql+psycopg://", 1)
        return url

    # On Vercel serverless without DATABASE_URL, /var/task is read-only; /tmp is writable
    if os.environ.get("VERCEL"):
        return "sqlite:////tmp/smartlife.db"

    instance_dir = BASE_DIR / "instance"
    instance_dir.mkdir(parents=True, exist_ok=True)
    db_path = (instance_dir / "smartlife.db").as_posix()
    return f"sqlite:///{db_path}"


class Config:
    """Base application configuration."""

    SECRET_KEY = os.environ.get("SECRET_KEY") or "smartlife-dev-secret-change-in-prod-9f4c2a"
    SQLALCHEMY_DATABASE_URI = _normalize_database_url(_resolve_db_url())
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
    }

    # Persistent Long-Lived Auth Cookies (Stay Signed In across days/weeks)
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = bool(os.environ.get("VERCEL") or os.environ.get("FLASK_ENV") == "production")
    PERMANENT_SESSION_LIFETIME = timedelta(days=30)
    REMEMBER_COOKIE_DURATION = timedelta(days=30)
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_SECURE = bool(os.environ.get("VERCEL") or os.environ.get("FLASK_ENV") == "production")

    # Security & CSRF
    WTF_CSRF_ENABLED = True
    WTF_CSRF_SSL_STRICT = False
    WTF_CSRF_TIME_LIMIT = 86400
    MAX_CONTENT_LENGTH = 4 * 1024 * 1024  # 4 MB safe upload/request limit

    # OTP Settings
    OTP_EXPIRY_MINUTES = 10
    OTP_RESEND_COOLDOWN_SECONDS = 60
    OTP_MAX_ATTEMPTS = 5

    # Email / SMTP Settings
    SMTP_HOST = os.environ.get("SMTP_HOST", "smtp.gmail.com")
    SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
    SMTP_EMAIL = os.environ.get("SMTP_EMAIL") or os.environ.get("SMTP_USER", "")
    SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD") or os.environ.get("SMTP_PASS", "")
    SMTP_USE_TLS = os.environ.get("SMTP_USE_TLS", "true").lower() == "true"
    MAIL_FROM_NAME = os.environ.get("MAIL_FROM_NAME", "SmartLife OS")
    RESEND_API_KEY = os.environ.get("RESEND_API_KEY", "")

    # Optional AI Enhancement
    GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")
    OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "")
    AI_MODEL = os.environ.get("AI_MODEL", "llama-3.1-8b-instant")

    # Scheduler
    ENABLE_SCHEDULER = os.environ.get("ENABLE_SCHEDULER", "true").lower() == "true" and not bool(
        os.environ.get("VERCEL")
    )


class TestingConfig(Config):
    """Isolated configuration for automated Pytest suite."""

    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    WTF_CSRF_ENABLED = False
    SESSION_COOKIE_SECURE = False
    REMEMBER_COOKIE_SECURE = False
    ENABLE_SCHEDULER = False
    OTP_RESEND_COOLDOWN_SECONDS = 1
