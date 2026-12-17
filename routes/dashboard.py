"""Centralized Smart Dashboard, Customizable Widgets, and Global Search."""
from __future__ import annotations

from datetime import datetime

from flask import Blueprint, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from database import db
from models.academic import Assignment, Examination, StudySession, Subject
from models.growth import Goal, JournalEntry, Notification, Reminder
from models.planning import MyDayActivity, Task, TimetableEntry
from models.user import DashboardWidget
from models.wellness import ExerciseLog, Habit, HabitLog, MealLog, SleepRecord, WaterLog
from services.ai_service import get_daily_recommendations_and_checklist
from services.analytics_service import build_analytics_report
from services.date_utils import DEFAULT_WIDGETS, ensure_user_defaults, get_local_date_str, get_local_time_str
from services.notification_service import check_due_reminders, compute_habit_streak, evaluate_achievements

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/dashboard")
@login_required
def index():
    if not current_user.onboarding_completed:
        return redirect(url_for("main.onboarding"))

    ensure_user_defaults(current_user)
    today_str = get_local_date_str(current_user)
    now_time = get_local_time_str(current_user)

    check_due_reminders(current_user.id, today_str, now_time)
    evaluate_achievements(current_user.id, today_str)

    widgets = (
        DashboardWidget.query.filter_by(user_id=current_user.id)
        .order_by(DashboardWidget.position.asc())
        .all()
    )

    # Real database data for dashboard cards
    tasks_today = Task.query.filter_by(user_id=current_user.id, due_date=today_str).all()
    pending_tasks = (
        Task.query.filter(Task.user_id == current_user.id, Task.status != "completed")
        .order_by(Task.due_date.asc().nullslast())
        .limit(8)
        .all()
    )
    all_user_tasks = Task.query.filter_by(user_id=current_user.id).all()
    completed_count = sum(1 for t in all_user_tasks if t.status == "completed")
    my_day_today = MyDayActivity.query.filter_by(user_id=current_user.id, activity_date=today_str).all()
    timetable_today = (
        TimetableEntry.query.filter_by(user_id=current_user.id, activity_date=today_str)
        .order_by(TimetableEntry.start_time.asc())
        .all()
    )

    meals_today = MealLog.query.filter_by(user_id=current_user.id, log_date=today_str).all()
    kcal_today = round(sum(float(m.calories or 0) for m in meals_today), 1)
    protein_today = round(sum(float(m.protein_g or 0) for m in meals_today), 1)
    water_today = sum(w.amount_ml for w in WaterLog.query.filter_by(user_id=current_user.id, log_date=today_str).all())
    exercise_today = ExerciseLog.query.filter_by(user_id=current_user.id, log_date=today_str).all()
    exercise_mins_today = sum(e.duration_minutes for e in exercise_today)
    study_mins_today = sum(
        s.duration_minutes
        for s in StudySession.query.filter_by(user_id=current_user.id, session_date=today_str).all()
    )
    latest_sleep = (
        SleepRecord.query.filter_by(user_id=current_user.id)
        .order_by(SleepRecord.sleep_date.desc())
        .first()
    )

    habits = Habit.query.filter_by(user_id=current_user.id, is_active=True).all()
    habit_cards = []
    for h in habits:
        done_today = HabitLog.query.filter_by(habit_id=h.id, log_date=today_str, completed=True).first() is not None
        habit_cards.append(
            {
                "habit": h,
                "done_today": done_today,
                "streak": compute_habit_streak(h.id, today_str),
            }
        )

    goals = Goal.query.filter_by(user_id=current_user.id, status="active").order_by(Goal.target_date.asc()).limit(5).all()
    upcoming_reminders = (
        Reminder.query.filter(
            Reminder.user_id == current_user.id,
            Reminder.is_enabled.is_(True),
            Reminder.remind_date >= today_str,
        )
        .order_by(Reminder.remind_date.asc(), Reminder.remind_time.asc())
        .limit(5)
        .all()
    )

    ai_recs = get_daily_recommendations_and_checklist(current_user, today_str)
    weekly_report = build_analytics_report(current_user.id, today_str, period="weekly")

    # Personalized greeting based on local hour
    try:
        hour = int(now_time.split(":")[0])
    except Exception:
        hour = datetime.now().hour
    greeting = "Good morning" if hour < 12 else ("Good afternoon" if hour < 17 else "Good evening")

    is_first_time_empty = (
        len(all_user_tasks) == 0 and len(meals_today) == 0 and len(timetable_today) == 0 and len(habits) == 0
    )

    return render_template(
        "dashboard.html",
        today_str=today_str,
        greeting=greeting,
        widgets=widgets,
        available_widget_defs=DEFAULT_WIDGETS,
        tasks_today=tasks_today,
        pending_tasks=pending_tasks,
        total_tasks=len(all_user_tasks),
        completed_tasks=completed_count,
        my_day_today=my_day_today,
        timetable_today=timetable_today,
        kcal_today=kcal_today,
        protein_today=protein_today,
        water_today=water_today,
        exercise_mins_today=exercise_mins_today,
        study_hours_today=round(study_mins_today / 60.0, 2),
        latest_sleep=latest_sleep,
        habit_cards=habit_cards,
        goals=goals,
        upcoming_reminders=upcoming_reminders,
        ai_recs=ai_recs,
        weekly_report=weekly_report,
        is_first_time_empty=is_first_time_empty,
    )


@dashboard_bp.route("/api/widgets", methods=["POST"])
@login_required
def manage_widgets():
    data = request.get_json(silent=True) or {}
    action = data.get("action")

    if action == "toggle":
        w = DashboardWidget.query.filter_by(id=data.get("widget_id"), user_id=current_user.id).first_or_404()
        w.is_visible = not w.is_visible
        db.session.commit()
        return jsonify({"ok": True, "is_visible": w.is_visible})

    if action == "reorder":
        order_ids = data.get("order_ids", [])
        for idx, wid in enumerate(order_ids):
            w = DashboardWidget.query.filter_by(id=wid, user_id=current_user.id).first()
            if w:
                w.position = idx
        db.session.commit()
        return jsonify({"ok": True})

    if action == "add":
        key = data.get("widget_key", "")
        match = next((d for d in DEFAULT_WIDGETS if d[0] == key), None)
        if not match:
            return jsonify({"ok": False, "error": "Unknown widget key"}), 400
        existing = DashboardWidget.query.filter_by(user_id=current_user.id, widget_key=key).first()
        if existing:
            existing.is_visible = True
        else:
            max_pos = DashboardWidget.query.filter_by(user_id=current_user.id).count()
            db.session.add(
                DashboardWidget(
                    user_id=current_user.id,
                    widget_key=match[0],
                    title=match[1],
                    position=max_pos,
                    is_visible=True,
                    size=match[3],
                )
            )
        db.session.commit()
        return jsonify({"ok": True})

    if action == "remove":
        w = DashboardWidget.query.filter_by(id=data.get("widget_id"), user_id=current_user.id).first_or_404()
        w.is_visible = False
        db.session.commit()
        return jsonify({"ok": True})

    if action == "reset":
        DashboardWidget.query.filter_by(user_id=current_user.id).delete()
        db.session.commit()
        ensure_user_defaults(current_user)
        return jsonify({"ok": True})

    return jsonify({"ok": False, "error": "Invalid action"}), 400


@dashboard_bp.route("/api/search")
@login_required
def global_search():
    q = (request.args.get("q") or "").strip()
    if len(q) < 2:
        return jsonify({"results": []})

    like = f"%{q}%"
    results = []

    for t in Task.query.filter(Task.user_id == current_user.id, Task.title.ilike(like)).limit(5).all():
        results.append({"type": "Task", "title": t.title, "meta": t.status, "url": "/tasks"})
    for s in Subject.query.filter(Subject.user_id == current_user.id, Subject.name.ilike(like)).limit(4).all():
        results.append({"type": "Subject", "title": s.name, "meta": s.code, "url": "/student"})
    for a in Assignment.query.filter(Assignment.user_id == current_user.id, Assignment.title.ilike(like)).limit(4).all():
        results.append({"type": "Assignment", "title": a.title, "meta": f"Due {a.due_date}", "url": "/student"})
    for g in Goal.query.filter(Goal.user_id == current_user.id, Goal.title.ilike(like)).limit(4).all():
        results.append({"type": "Goal", "title": g.title, "meta": f"{g.progress_pct}%", "url": "/goals"})
    for h in Habit.query.filter(Habit.user_id == current_user.id, Habit.name.ilike(like)).limit(4).all():
        results.append({"type": "Habit", "title": h.name, "meta": h.frequency, "url": "/habits"})
    for md in MyDayActivity.query.filter(MyDayActivity.user_id == current_user.id, MyDayActivity.title.ilike(like)).limit(4).all():
        results.append({"type": "My Day", "title": md.title, "meta": md.activity_date, "url": "/my-day"})
    for j in JournalEntry.query.filter(
        JournalEntry.user_id == current_user.id,
        (JournalEntry.accomplishments.ilike(like)) | (JournalEntry.personal_notes.ilike(like)),
    ).limit(4).all():
        results.append({"type": "Journal", "title": f"Reflection {j.entry_date}", "meta": j.mood, "url": "/journal"})
    for r in Reminder.query.filter(Reminder.user_id == current_user.id, Reminder.title.ilike(like)).limit(4).all():
        results.append({"type": "Reminder", "title": r.title, "meta": f"{r.remind_date} {r.remind_time}", "url": "/reminders"})

    return jsonify({"results": results})
