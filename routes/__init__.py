"""Blueprint registration for SmartLife OS."""
from __future__ import annotations

from flask import Flask


def register_blueprints(app: Flask) -> None:
    from routes.ai_assistant import ai_bp
    from routes.analytics import analytics_bp
    from routes.auth import auth_bp
    from routes.dashboard import dashboard_bp
    from routes.focus import focus_bp
    from routes.goals import goals_bp
    from routes.journal import journal_bp
    from routes.main import main_bp
    from routes.my_day import my_day_bp
    from routes.reminders import reminders_bp
    from routes.settings import settings_bp
    from routes.student import student_bp
    from routes.sync import sync_bp
    from routes.tasks import tasks_bp
    from routes.timetable import timetable_bp
    from routes.wellness import wellness_bp

    for bp in (
        main_bp,
        auth_bp,
        dashboard_bp,
        my_day_bp,
        tasks_bp,
        timetable_bp,
        student_bp,
        wellness_bp,
        goals_bp,
        reminders_bp,
        analytics_bp,
        focus_bp,
        journal_bp,
        ai_bp,
        settings_bp,
        sync_bp,
    ):
        app.register_blueprint(bp)
