"""User, authentication, preference, widget, and audit log models."""
from __future__ import annotations

from datetime import datetime, timezone

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from database import db


def utcnow() -> datetime:
    """Return timezone-naive UTC datetime for consistent SQLite/Postgres storage."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(UserMixin, db.Model):
    """Registered SmartLife OS user account."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    user_type = db.Column(db.String(20), nullable=False, default="general")  # 'student' | 'general'
    is_verified = db.Column(db.Boolean, nullable=False, default=False)
    onboarding_completed = db.Column(db.Boolean, nullable=False, default=False)

    avatar_url = db.Column(db.String(500), default="")
    bio = db.Column(db.String(400), default="")
    timezone_name = db.Column(db.String(64), default="Asia/Kolkata")

    # Personalized daily goals (set during onboarding or edited in Settings)
    daily_calorie_target = db.Column(db.Integer, nullable=False, default=2000)
    daily_protein_target = db.Column(db.Integer, nullable=False, default=75)
    daily_water_target_ml = db.Column(db.Integer, nullable=False, default=2500)
    daily_exercise_target_minutes = db.Column(db.Integer, nullable=False, default=30)
    daily_sleep_target_hours = db.Column(db.Float, nullable=False, default=8.0)
    daily_study_target_hours = db.Column(db.Float, nullable=False, default=3.0)

    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)
    last_login_at = db.Column(db.DateTime, nullable=True)

    preferences = db.relationship(
        "UserPreference", backref="user", uselist=False, cascade="all, delete-orphan"
    )
    widgets = db.relationship(
        "DashboardWidget", backref="user", cascade="all, delete-orphan", order_by="DashboardWidget.position"
    )

    def set_password(self, raw_password: str) -> None:
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password: str) -> bool:
        return check_password_hash(self.password_hash, raw_password)

    def to_profile_dict(self) -> dict:
        return {
            "id": self.id,
            "full_name": self.full_name,
            "email": self.email,
            "user_type": self.user_type,
            "is_verified": self.is_verified,
            "onboarding_completed": self.onboarding_completed,
            "bio": self.bio or "",
            "timezone_name": self.timezone_name or "Asia/Kolkata",
            "daily_calorie_target": self.daily_calorie_target,
            "daily_protein_target": self.daily_protein_target,
            "daily_water_target_ml": self.daily_water_target_ml,
            "daily_exercise_target_minutes": self.daily_exercise_target_minutes,
            "daily_sleep_target_hours": self.daily_sleep_target_hours,
            "daily_study_target_hours": self.daily_study_target_hours,
        }


class UserPreference(db.Model):
    """Per-user UI, notification, format, and custom category preferences."""

    __tablename__ = "user_preferences"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    theme = db.Column(db.String(16), nullable=False, default="light")  # 'light' | 'dark'
    time_format = db.Column(db.String(8), nullable=False, default="12h")  # '12h' | '24h'
    date_format = db.Column(db.String(20), nullable=False, default="YYYY-MM-DD")
    week_start = db.Column(db.String(12), nullable=False, default="monday")
    email_notifications = db.Column(db.Boolean, nullable=False, default=True)
    browser_notifications = db.Column(db.Boolean, nullable=False, default=False)
    reminder_lead_minutes = db.Column(db.Integer, nullable=False, default=15)
    privacy_hide_journal_preview = db.Column(db.Boolean, nullable=False, default=True)
    custom_categories_json = db.Column(db.Text, nullable=False, default="[]")
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)


class OTPVerification(db.Model):
    """Hashed 6-digit OTP verification records with expiry, cooldown, and attempt tracking."""

    __tablename__ = "otp_verifications"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    email = db.Column(db.String(255), nullable=False, index=True)
    purpose = db.Column(db.String(32), nullable=False, default="register")  # 'register' | 'reset_password'
    code_hash = db.Column(db.String(255), nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    attempts = db.Column(db.Integer, nullable=False, default=0)
    max_attempts = db.Column(db.Integer, nullable=False, default=5)
    resend_count = db.Column(db.Integer, nullable=False, default=0)
    last_sent_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    used_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class DashboardWidget(db.Model):
    """Customizable per-user dashboard widget layout."""

    __tablename__ = "dashboard_widgets"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    widget_key = db.Column(db.String(64), nullable=False)
    title = db.Column(db.String(100), nullable=False)
    position = db.Column(db.Integer, nullable=False, default=0)
    is_visible = db.Column(db.Boolean, nullable=False, default=True)
    size = db.Column(db.String(16), nullable=False, default="col-lg-6")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class ActivityLog(db.Model):
    """Lightweight user activity trail for transparency and security."""

    __tablename__ = "activity_logs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    action = db.Column(db.String(64), nullable=False)
    module = db.Column(db.String(64), nullable=False)
    summary = db.Column(db.String(255), nullable=False)
    meta_json = db.Column(db.Text, nullable=False, default="{}")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)
