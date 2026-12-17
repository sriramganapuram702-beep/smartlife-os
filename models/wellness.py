"""Wellness, nutrition, exercise, habits, sleep, and digital wellbeing models."""
from __future__ import annotations

from database import db
from models.user import utcnow


class MealLog(db.Model):
    """User's meal & optional nutrition record (informational only)."""

    __tablename__ = "meals"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    log_date = db.Column(db.String(10), nullable=False, index=True)
    log_time = db.Column(db.String(5), nullable=False, default="08:30")
    meal_category = db.Column(db.String(20), nullable=False, default="breakfast")  # breakfast|lunch|snacks|dinner
    food_name = db.Column(db.String(200), nullable=False)
    calories = db.Column(db.Float, nullable=True)
    protein_g = db.Column(db.Float, nullable=True)
    carbs_g = db.Column(db.Float, nullable=True)
    fat_g = db.Column(db.Float, nullable=True)
    fruits_servings = db.Column(db.Float, nullable=False, default=0.0)
    veggies_servings = db.Column(db.Float, nullable=False, default=0.0)
    notes = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class WaterLog(db.Model):
    """Water intake log in milliliters (isolated from meal records)."""

    __tablename__ = "water_logs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    log_date = db.Column(db.String(10), nullable=False, index=True)
    amount_ml = db.Column(db.Integer, nullable=False, default=250)
    note = db.Column(db.String(120), default="")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class ExerciseLog(db.Model):
    """Physical activity & exercise log."""

    __tablename__ = "exercise"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    log_date = db.Column(db.String(10), nullable=False, index=True)
    activity_type = db.Column(db.String(64), nullable=False, default="Walking")
    duration_minutes = db.Column(db.Integer, nullable=False, default=30)
    distance_km = db.Column(db.Float, nullable=True)
    completed = db.Column(db.Boolean, nullable=False, default=True)
    notes = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class Habit(db.Model):
    """Custom habit definition."""

    __tablename__ = "habits"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name = db.Column(db.String(160), nullable=False)
    category = db.Column(db.String(64), nullable=False, default="Routine")
    frequency = db.Column(db.String(20), nullable=False, default="daily")  # daily | weekly | custom
    target_count = db.Column(db.Integer, nullable=False, default=1)
    schedule_days = db.Column(db.String(64), nullable=False, default="Mon,Tue,Wed,Thu,Fri,Sat,Sun")
    color = db.Column(db.String(16), nullable=False, default="#10b981")
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    logs = db.relationship("HabitLog", backref="habit", cascade="all, delete-orphan")


class HabitLog(db.Model):
    """Daily habit completion check-in."""

    __tablename__ = "habit_logs"
    __table_args__ = (db.UniqueConstraint("habit_id", "log_date", name="uq_habit_log_date"),)

    id = db.Column(db.Integer, primary_key=True)
    habit_id = db.Column(db.Integer, db.ForeignKey("habits.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    log_date = db.Column(db.String(10), nullable=False, index=True)
    count_done = db.Column(db.Integer, nullable=False, default=1)
    completed = db.Column(db.Boolean, nullable=False, default=True)
    note = db.Column(db.String(200), default="")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class SleepRecord(db.Model):
    """Personal sleep schedule & duration log (non-medical)."""

    __tablename__ = "sleep_records"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    sleep_date = db.Column(db.String(10), nullable=False, index=True)
    planned_bedtime = db.Column(db.String(5), default="22:30")
    planned_wakeup = db.Column(db.String(5), default="06:30")
    actual_bedtime = db.Column(db.String(5), nullable=False, default="23:00")
    actual_wakeup = db.Column(db.String(5), nullable=False, default="07:00")
    duration_hours = db.Column(db.Float, nullable=False, default=8.0)
    notes = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class EntertainmentLog(db.Model):
    """Digital wellbeing & screen/entertainment tracking."""

    __tablename__ = "entertainment_logs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    log_date = db.Column(db.String(10), nullable=False, index=True)
    category = db.Column(db.String(32), nullable=False, default="youtube")
    title = db.Column(db.String(160), default="")
    duration_minutes = db.Column(db.Integer, nullable=False, default=30)
    daily_limit_minutes = db.Column(db.Integer, nullable=True, default=90)
    notes = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
