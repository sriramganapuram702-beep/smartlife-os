"""Growth, goals, reminders, notifications, achievements, journal, focus, and sync snapshot models."""
from __future__ import annotations

from database import db
from models.user import utcnow


class Goal(db.Model):
    """Short-term or long-term personal/academic/professional goal."""

    __tablename__ = "goals"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, default="")
    goal_type = db.Column(db.String(24), nullable=False, default="monthly")
    category = db.Column(db.String(64), nullable=False, default="Personal Development")
    start_date = db.Column(db.String(10), nullable=False)
    target_date = db.Column(db.String(10), nullable=False, index=True)
    progress_pct = db.Column(db.Integer, nullable=False, default=0)
    status = db.Column(db.String(20), nullable=False, default="active")  # active | completed | paused
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    milestones = db.relationship("GoalMilestone", backref="goal", cascade="all, delete-orphan")


class GoalMilestone(db.Model):
    """Milestone step within a Goal."""

    __tablename__ = "goal_milestones"

    id = db.Column(db.Integer, primary_key=True)
    goal_id = db.Column(db.Integer, db.ForeignKey("goals.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    due_date = db.Column(db.String(10), nullable=True)
    is_completed = db.Column(db.Boolean, nullable=False, default=False)
    completed_at = db.Column(db.DateTime, nullable=True)


class Reminder(db.Model):
    """Centralized reminder across tasks, meals, study, sleep, water, goals, and custom events."""

    __tablename__ = "reminders"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    category = db.Column(db.String(32), nullable=False, default="personal")
    remind_date = db.Column(db.String(10), nullable=False, index=True)
    remind_time = db.Column(db.String(5), nullable=False)
    repeat_rule = db.Column(db.String(20), nullable=False, default="none")
    is_enabled = db.Column(db.Boolean, nullable=False, default=True)
    snoozed_until = db.Column(db.DateTime, nullable=True)
    last_triggered_at = db.Column(db.DateTime, nullable=True)
    notes = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class Notification(db.Model):
    """In-app notification history item."""

    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = db.Column(db.String(160), nullable=False)
    message = db.Column(db.String(400), nullable=False)
    category = db.Column(db.String(32), nullable=False, default="info")
    link_url = db.Column(db.String(255), default="/dashboard")
    is_read = db.Column(db.Boolean, nullable=False, default=False, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)


class Achievement(db.Model):
    """Positive gamification badge definition."""

    __tablename__ = "achievements"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(64), unique=True, nullable=False)
    title = db.Column(db.String(120), nullable=False)
    description = db.Column(db.String(255), nullable=False)
    icon = db.Column(db.String(32), nullable=False, default="bi-award")
    badge_color = db.Column(db.String(24), nullable=False, default="#6366f1")
    milestone_type = db.Column(db.String(32), nullable=False)
    threshold = db.Column(db.Integer, nullable=False, default=1)


class UserAchievement(db.Model):
    """Unlocked achievement per user."""

    __tablename__ = "user_achievements"
    __table_args__ = (db.UniqueConstraint("user_id", "achievement_id", name="uq_user_achievement"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    achievement_id = db.Column(db.Integer, db.ForeignKey("achievements.id", ondelete="CASCADE"), nullable=False)
    unlocked_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    achievement = db.relationship("Achievement")


class JournalEntry(db.Model):
    """Private daily reflection & journal entry."""

    __tablename__ = "journal_entries"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    entry_date = db.Column(db.String(10), nullable=False, index=True)
    accomplishments = db.Column(db.Text, default="")
    learned = db.Column(db.Text, default="")
    important_events = db.Column(db.Text, default="")
    personal_notes = db.Column(db.Text, default="")
    tomorrow_priorities = db.Column(db.Text, default="")
    mood = db.Column(db.String(32), default="Balanced")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)


class FocusSession(db.Model):
    """Focus Mode timer session linked to task or subject."""

    __tablename__ = "focus_sessions"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    session_date = db.Column(db.String(10), nullable=False, index=True)
    duration_minutes = db.Column(db.Integer, nullable=False, default=25)
    break_minutes = db.Column(db.Integer, nullable=False, default=5)
    task_id = db.Column(db.Integer, db.ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True)
    subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True)
    status = db.Column(db.String(20), nullable=False, default="completed")
    started_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    ended_at = db.Column(db.DateTime, nullable=True)


class UserSyncSnapshot(db.Model):
    """Server-side JSON snapshot for dual-tier persistence & auto-hydration."""

    __tablename__ = "user_sync_snapshots"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    snapshot_json = db.Column(db.Text, nullable=False, default="{}")
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)
