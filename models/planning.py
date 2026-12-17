"""Planning models: Tasks, Subtasks, Dependencies, History, Timetable, My Day, Daily Submissions."""
from __future__ import annotations

from database import db
from models.user import utcnow


class Task(db.Model):
    """Advanced user task with priority, duration, recurrence, and cross-module links."""

    __tablename__ = "tasks"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, default="")
    category = db.Column(db.String(64), nullable=False, default="General")
    priority = db.Column(db.String(16), nullable=False, default="medium")  # low | medium | high | urgent
    start_date = db.Column(db.String(10), nullable=True)  # YYYY-MM-DD local date
    due_date = db.Column(db.String(10), nullable=True, index=True)
    due_time = db.Column(db.String(5), nullable=True)  # HH:MM
    estimated_minutes = db.Column(db.Integer, nullable=False, default=30)
    actual_minutes = db.Column(db.Integer, nullable=False, default=0)
    status = db.Column(db.String(20), nullable=False, default="pending", index=True)
    repeat_rule = db.Column(db.String(20), nullable=False, default="none")  # none | daily | weekly | monthly
    reminder_time = db.Column(db.String(16), nullable=True)
    attachment_note = db.Column(db.String(255), default="")
    notes = db.Column(db.Text, default="")
    subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True)
    goal_id = db.Column(db.Integer, db.ForeignKey("goals.id", ondelete="SET NULL"), nullable=True)
    postpone_count = db.Column(db.Integer, nullable=False, default=0)
    completed_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    subtasks = db.relationship("Subtask", backref="task", cascade="all, delete-orphan", order_by="Subtask.position")
    history = db.relationship(
        "TaskHistory", backref="task", cascade="all, delete-orphan", order_by="TaskHistory.created_at.desc()"
    )


class Subtask(db.Model):
    """Checklist subtask belonging to a Task."""

    __tablename__ = "subtasks"

    id = db.Column(db.Integer, primary_key=True)
    task_id = db.Column(db.Integer, db.ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    is_completed = db.Column(db.Boolean, nullable=False, default=False)
    position = db.Column(db.Integer, nullable=False, default=0)


class TaskDependency(db.Model):
    """Dependency edge indicating task_id waits on depends_on_task_id."""

    __tablename__ = "task_dependencies"

    id = db.Column(db.Integer, primary_key=True)
    task_id = db.Column(db.Integer, db.ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False, index=True)
    depends_on_task_id = db.Column(db.Integer, db.ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)


class TaskHistory(db.Model):
    """Audit history for status changes, reschedules, and completion events."""

    __tablename__ = "task_history"

    id = db.Column(db.Integer, primary_key=True)
    task_id = db.Column(db.Integer, db.ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    event_type = db.Column(db.String(32), nullable=False)
    old_value = db.Column(db.String(120), default="")
    new_value = db.Column(db.String(120), default="")
    note = db.Column(db.String(255), default="")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class TimetableEntry(db.Model):
    """Time-blocked schedule activity across daily, weekly, and monthly views."""

    __tablename__ = "timetable"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, default="")
    activity_date = db.Column(db.String(10), nullable=False, index=True)  # YYYY-MM-DD
    start_time = db.Column(db.String(5), nullable=False)  # HH:MM
    end_time = db.Column(db.String(5), nullable=False)  # HH:MM
    category = db.Column(db.String(64), nullable=False, default="Personal")
    block_type = db.Column(db.String(32), nullable=False, default="personal")
    repeat_rule = db.Column(db.String(20), nullable=False, default="none")
    color = db.Column(db.String(16), nullable=False, default="#6366f1")
    is_fixed = db.Column(db.Boolean, nullable=False, default=False)
    status = db.Column(db.String(20), nullable=False, default="pending")
    linked_task_id = db.Column(db.Integer, db.ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True)
    linked_subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True)
    linked_goal_id = db.Column(db.Integer, db.ForeignKey("goals.id", ondelete="SET NULL"), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class MyDayActivity(db.Model):
    """Structured My Day timeline item organized by morning/afternoon/evening/night."""

    __tablename__ = "my_day_activities"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, default="")
    activity_date = db.Column(db.String(10), nullable=False, index=True)
    time_of_day = db.Column(db.String(16), nullable=False, default="morning")  # morning|afternoon|evening|night
    start_time = db.Column(db.String(5), default="09:00")
    end_time = db.Column(db.String(5), default="10:00")
    category = db.Column(db.String(64), nullable=False, default="Routine")
    priority = db.Column(db.String(16), nullable=False, default="medium")
    status = db.Column(db.String(20), nullable=False, default="pending")  # pending|completed|skipped|postponed|rescheduled
    reminder_time = db.Column(db.String(5), default="")
    repeat_rule = db.Column(db.String(20), nullable=False, default="none")
    notes = db.Column(db.Text, default="")
    linked_task_id = db.Column(db.Integer, db.ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True)
    linked_timetable_id = db.Column(db.Integer, db.ForeignKey("timetable.id", ondelete="SET NULL"), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)


class DailySubmission(db.Model):
    """Permanent daily snapshot archived when the user completes/submits a day."""

    __tablename__ = "daily_submissions"
    __table_args__ = (db.UniqueConstraint("user_id", "summary_date", name="uq_daily_submission_user_date"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    summary_date = db.Column(db.String(10), nullable=False, index=True)
    my_day_completed = db.Column(db.Integer, nullable=False, default=0)
    my_day_total = db.Column(db.Integer, nullable=False, default=0)
    tasks_completed = db.Column(db.Integer, nullable=False, default=0)
    calories_total = db.Column(db.Float, nullable=False, default=0.0)
    protein_total = db.Column(db.Float, nullable=False, default=0.0)
    carbs_total = db.Column(db.Float, nullable=False, default=0.0)
    fat_total = db.Column(db.Float, nullable=False, default=0.0)
    water_ml = db.Column(db.Integer, nullable=False, default=0)
    exercise_minutes = db.Column(db.Integer, nullable=False, default=0)
    sleep_hours = db.Column(db.Float, nullable=False, default=0.0)
    focus_minutes = db.Column(db.Integer, nullable=False, default=0)
    habits_completed = db.Column(db.Integer, nullable=False, default=0)
    summary_json = db.Column(db.Text, nullable=False, default="{}")
    submitted_at = db.Column(db.DateTime, nullable=False, default=utcnow)
