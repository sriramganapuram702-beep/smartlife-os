"""Focus Mode routes: Pomodoro / custom focus timer and session history."""
from __future__ import annotations

from flask import Blueprint, jsonify, render_template, request
from flask_login import current_user, login_required

from database import db
from models.academic import StudySession, Subject
from models.growth import FocusSession
from models.planning import Task
from models.user import utcnow
from services.date_utils import get_local_date_str
from services.notification_service import evaluate_achievements

focus_bp = Blueprint("focus", __name__, url_prefix="/focus")


@focus_bp.route("/")
@login_required
def index():
    today_str = get_local_date_str(current_user)
    tasks = Task.query.filter(Task.user_id == current_user.id, Task.status != "completed").all()
    subjects = Subject.query.filter_by(user_id=current_user.id).all()
    sessions = (
        FocusSession.query.filter_by(user_id=current_user.id)
        .order_by(FocusSession.started_at.desc())
        .limit(20)
        .all()
    )
    total_focus_mins = sum(s.duration_minutes for s in sessions if s.status == "completed")
    return render_template(
        "focus.html",
        today_str=today_str,
        tasks=tasks,
        subjects=subjects,
        sessions=sessions,
        total_focus_mins=total_focus_mins,
    )


@focus_bp.route("/api/complete", methods=["POST"])
@login_required
def complete_session():
    data = request.get_json(silent=True) or {}
    today_str = get_local_date_str(current_user, data.get("session_date"))
    duration = max(1, int(data.get("duration_minutes", 25) or 25))
    break_mins = max(0, int(data.get("break_minutes", 5) or 5))
    task_id = data.get("task_id") or None
    subject_id = data.get("subject_id") or None
    status = data.get("status", "completed")
    if status not in ("completed", "ended_early"):
        status = "completed"

    fs = FocusSession(
        user_id=current_user.id,
        session_date=today_str,
        duration_minutes=duration,
        break_minutes=break_mins,
        task_id=int(task_id) if task_id else None,
        subject_id=int(subject_id) if subject_id else None,
        status=status,
        ended_at=utcnow(),
    )
    db.session.add(fs)

    if status == "completed" and subject_id:
        db.session.add(
            StudySession(
                user_id=current_user.id,
                subject_id=int(subject_id),
                session_date=today_str,
                duration_minutes=duration,
                topic="Focus Mode Sprint",
                session_type="study",
            )
        )
    if status == "completed" and task_id:
        t = Task.query.filter_by(id=int(task_id), user_id=current_user.id).first()
        if t:
            t.actual_minutes = (t.actual_minutes or 0) + duration

    db.session.commit()
    evaluate_achievements(current_user.id, today_str)
    return jsonify({"ok": True, "session_id": fs.id})
