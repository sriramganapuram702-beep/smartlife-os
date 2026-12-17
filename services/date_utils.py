"""Local-timezone date helpers and per-user default widget initialization."""
from __future__ import annotations

import re
from datetime import datetime
from zoneinfo import ZoneInfo

from flask import request

from database import db
from models.user import DashboardWidget, User, UserPreference

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

DEFAULT_WIDGETS = [
    ("daily_progress", "Today's Progress & Targets", 0, "col-lg-6"),
    ("todays_timetable", "Today's Timetable", 1, "col-lg-6"),
    ("upcoming_tasks", "Upcoming Tasks & Deadlines", 2, "col-lg-6"),
    ("wellness_pulse", "Nutrition, Hydration & Activity", 3, "col-lg-6"),
    ("habit_streaks", "Habits & Streaks", 4, "col-lg-4"),
    ("sleep_recovery", "Sleep Schedule", 5, "col-lg-4"),
    ("goal_progress", "Active Goals", 6, "col-lg-4"),
    ("ai_recommendations", "AI Assistant Insights", 7, "col-lg-6"),
    ("weekly_chart", "Weekly Productivity Pulse", 8, "col-lg-6"),
]


def get_local_date_str(user: User | None = None, explicit: str | None = None) -> str:
    """
    Resolve local YYYY-MM-DD date string without UTC off-by-one resets.
    Checks explicit arg -> request arg/header -> user timezone -> server local date.
    """
    candidates = [
        explicit,
        request.args.get("date") if request else None,
        request.headers.get("X-Local-Date") if request else None,
    ]
    for c in candidates:
        if c and DATE_RE.match(c.strip()):
            return c.strip()

    tz_name = (user.timezone_name if user and user.timezone_name else "Asia/Kolkata")
    try:
        return datetime.now(ZoneInfo(tz_name)).strftime("%Y-%m-%d")
    except Exception:
        return datetime.now().strftime("%Y-%m-%d")


def get_local_time_str(user: User | None = None) -> str:
    """Return local HH:MM string in user's configured timezone."""
    tz_name = (user.timezone_name if user and user.timezone_name else "Asia/Kolkata")
    try:
        return datetime.now(ZoneInfo(tz_name)).strftime("%H:%M")
    except Exception:
        return datetime.now().strftime("%H:%M")


def ensure_user_defaults(user: User) -> None:
    """Ensure preferences and customizable dashboard widgets exist for a user."""
    if not user.preferences:
        pref = UserPreference(user_id=user.id)
        db.session.add(pref)

    if DashboardWidget.query.filter_by(user_id=user.id).count() == 0:
        for key, title, pos, size in DEFAULT_WIDGETS:
            db.session.add(
                DashboardWidget(
                    user_id=user.id,
                    widget_key=key,
                    title=title,
                    position=pos,
                    is_visible=True,
                    size=size,
                )
            )
    db.session.commit()
