"""Startup seeding for achievement milestones."""
from __future__ import annotations

from database import db
from models.growth import Achievement

ACHIEVEMENTS_SEED = [
    ("first_task", "First Step Taken", "Completed your very first task in SmartLife OS.", "bi-check2-circle", "#6366f1", "tasks", 1),
    ("task_10", "Momentum Builder", "Completed 10 tasks across your life planner.", "bi-lightning-charge", "#8b5cf6", "tasks", 10),
    ("first_goal", "Visionary Achiever", "Completed your first personal or academic goal.", "bi-trophy", "#f59e0b", "goals", 1),
    ("habit_7", "7-Day Consistency Streak", "Maintained a habit streak for 7 consecutive days.", "bi-fire", "#10b981", "streak", 7),
    ("habit_14", "14-Day Routine Master", "Sustained a 14-day habit streak with steady rhythm.", "bi-stars", "#06b6d4", "streak", 14),
    ("habit_30", "30-Day Life Architect", "Achieved an inspiring 30-day habit consistency streak.", "bi-award", "#ec4899", "streak", 30),
    ("study_10h", "Deep Scholar", "Logged 10+ hours of focused study sessions.", "bi-book", "#3b82f6", "study_minutes", 600),
    ("focus_5", "Flow State Pioneer", "Completed 5 distraction-free Focus Mode sessions.", "bi-bullseye", "#14b8a6", "focus", 5),
]


def seed_initial_data() -> None:
    """Idempotently populate achievement definitions."""
    existing_codes = {a.code for a in Achievement.query.all()}
    new_achievements = []
    for code, title, desc, icon, color, mtype, thresh in ACHIEVEMENTS_SEED:
        if code not in existing_codes:
            new_achievements.append(
                Achievement(
                    code=code,
                    title=title,
                    description=desc,
                    icon=icon,
                    badge_color=color,
                    milestone_type=mtype,
                    threshold=thresh,
                )
            )
    if new_achievements:
        db.session.add_all(new_achievements)
        db.session.commit()
