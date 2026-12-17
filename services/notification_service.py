"""Notification engine, reminder evaluation, habit streak math, and achievement checks."""
from __future__ import annotations

from datetime import date, datetime, timedelta

from database import db
from models.academic import StudySession
from models.growth import Achievement, FocusSession, Goal, Notification, Reminder, UserAchievement
from models.planning import Task
from models.user import utcnow
from models.wellness import Habit, HabitLog


def create_notification(user_id: int, title: str, message: str, category: str = "info", link_url: str = "/dashboard") -> Notification:
    """Create an in-app notification for a user."""
    notif = Notification(
        user_id=user_id,
        title=title[:160],
        message=message[:400],
        category=category,
        link_url=link_url,
    )
    db.session.add(notif)
    db.session.commit()
    return notif


def compute_habit_streak(habit_id: int, reference_date: str) -> int:
    """Compute consecutive days completed ending on reference_date (or yesterday if today not yet logged)."""
    logs = (
        HabitLog.query.filter_by(habit_id=habit_id, completed=True)
        .order_by(HabitLog.log_date.desc())
        .all()
    )
    completed_dates = {log.log_date for log in logs}
    if not completed_dates:
        return 0

    try:
        ref = date.fromisoformat(reference_date)
    except ValueError:
        ref = date.today()

    cursor = ref if ref.isoformat() in completed_dates else ref - timedelta(days=1)
    streak = 0
    while cursor.isoformat() in completed_dates:
        streak += 1
        cursor -= timedelta(days=1)
    return streak


def compute_max_user_streak(user_id: int, reference_date: str) -> int:
    """Return the highest current habit streak across a user's active habits."""
    habits = Habit.query.filter_by(user_id=user_id, is_active=True).all()
    if not habits:
        return 0
    return max((compute_habit_streak(h.id, reference_date) for h in habits), default=0)


def check_due_reminders(user_id: int, local_date: str, local_time: str) -> list[Notification]:
    """
    Evaluate enabled reminders for user_id and trigger in-app notifications without duplicates.
    """
    now = utcnow()
    reminders = Reminder.query.filter_by(user_id=user_id, is_enabled=True, remind_date=local_date).all()
    created: list[Notification] = []
    for rem in reminders:
        if rem.snoozed_until and rem.snoozed_until > now:
            continue
        if rem.remind_time > local_time:
            continue
        if rem.last_triggered_at and rem.last_triggered_at.strftime("%Y-%m-%d") == local_date:
            continue

        notif = Notification(
            user_id=user_id,
            title=f"Reminder: {rem.title}",
            message=rem.notes or f"Scheduled {rem.category} reminder at {rem.remind_time}.",
            category="reminder",
            link_url="/reminders",
        )
        db.session.add(notif)
        rem.last_triggered_at = now

        # Advance recurring reminders safely
        if rem.repeat_rule == "daily":
            next_day = date.fromisoformat(rem.remind_date) + timedelta(days=1)
            rem.remind_date = next_day.isoformat()
        elif rem.repeat_rule == "weekly":
            next_day = date.fromisoformat(rem.remind_date) + timedelta(days=7)
            rem.remind_date = next_day.isoformat()
        elif rem.repeat_rule == "monthly":
            next_day = date.fromisoformat(rem.remind_date) + timedelta(days=30)
            rem.remind_date = next_day.isoformat()

        created.append(notif)

    if created:
        db.session.commit()
    return created


def evaluate_achievements(user_id: int, reference_date: str) -> list[Achievement]:
    """Unlock milestone achievements based on actual user database records."""
    completed_tasks = Task.query.filter_by(user_id=user_id, status="completed").count()
    completed_goals = Goal.query.filter_by(user_id=user_id, status="completed").count()
    focus_count = FocusSession.query.filter_by(user_id=user_id, status="completed").count()
    study_mins = (
        db.session.query(db.func.coalesce(db.func.sum(StudySession.duration_minutes), 0))
        .filter_by(user_id=user_id)
        .scalar()
        or 0
    )
    max_streak = compute_max_user_streak(user_id, reference_date)

    metrics = {
        "tasks": completed_tasks,
        "goals": completed_goals,
        "streak": max_streak,
        "study_minutes": int(study_mins),
        "focus": focus_count,
    }

    already_unlocked = {
        ua.achievement_id for ua in UserAchievement.query.filter_by(user_id=user_id).all()
    }
    newly_unlocked: list[Achievement] = []

    for ach in Achievement.query.all():
        if ach.id in already_unlocked:
            continue
        if metrics.get(ach.milestone_type, 0) >= ach.threshold:
            db.session.add(UserAchievement(user_id=user_id, achievement_id=ach.id))
            db.session.add(
                Notification(
                    user_id=user_id,
                    title=f"Milestone Unlocked: {ach.title}",
                    message=ach.description,
                    category="achievement",
                    link_url="/achievements",
                )
            )
            newly_unlocked.append(ach)

    if newly_unlocked:
        db.session.commit()
    return newly_unlocked
