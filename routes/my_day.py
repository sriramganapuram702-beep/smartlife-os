"""My Day central daily management & End-of-Day Forever Calendar History."""
from __future__ import annotations

import json
from datetime import date, timedelta

from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from database import db
from models.planning import DailySubmission, MyDayActivity, Task, TimetableEntry
from models.wellness import ExerciseLog, HabitLog, MealLog, SleepRecord, WaterLog
from services.date_utils import get_local_date_str

my_day_bp = Blueprint("my_day", __name__, url_prefix="/my-day")


@my_day_bp.route("/")
@login_required
def index():
    selected_date = get_local_date_str(current_user)
    activities = (
        MyDayActivity.query.filter_by(user_id=current_user.id, activity_date=selected_date)
        .order_by(MyDayActivity.start_time.asc())
        .all()
    )
    sections = {
        "morning": [a for a in activities if a.time_of_day == "morning"],
        "afternoon": [a for a in activities if a.time_of_day == "afternoon"],
        "evening": [a for a in activities if a.time_of_day == "evening"],
        "night": [a for a in activities if a.time_of_day == "night"],
    }
    submission = DailySubmission.query.filter_by(user_id=current_user.id, summary_date=selected_date).first()
    history = (
        DailySubmission.query.filter_by(user_id=current_user.id)
        .order_by(DailySubmission.summary_date.desc())
        .limit(31)
        .all()
    )
    tasks_available = Task.query.filter(
        Task.user_id == current_user.id, Task.status != "completed"
    ).limit(20).all()
    return render_template(
        "my_day.html",
        selected_date=selected_date,
        sections=sections,
        submission=submission,
        history=history,
        tasks_available=tasks_available,
    )


@my_day_bp.route("/add", methods=["POST"])
@login_required
def add_activity():
    title = (request.form.get("title") or "").strip()
    if not title:
        flash("Activity title is required.", "danger")
        return redirect(url_for("my_day.index"))

    act_date = get_local_date_str(current_user, request.form.get("activity_date"))
    time_of_day = request.form.get("time_of_day", "morning")
    if time_of_day not in ("morning", "afternoon", "evening", "night"):
        time_of_day = "morning"
    start_time = request.form.get("start_time", "09:00") or "09:00"
    end_time = request.form.get("end_time", "10:00") or "10:00"
    category = (request.form.get("category") or "Routine").strip()
    priority = request.form.get("priority", "medium")
    linked_task_id = request.form.get("linked_task_id", type=int)

    # Sync to timetable without creating duplicate records when requested
    tt_id = None
    if request.form.get("sync_timetable") == "on":
        tt = TimetableEntry(
            user_id=current_user.id,
            title=title,
            description=request.form.get("description", ""),
            activity_date=act_date,
            start_time=start_time,
            end_time=end_time,
            category=category,
            block_type="personal",
            linked_task_id=linked_task_id,
        )
        db.session.add(tt)
        db.session.flush()
        tt_id = tt.id

    item = MyDayActivity(
        user_id=current_user.id,
        title=title,
        description=request.form.get("description", ""),
        activity_date=act_date,
        time_of_day=time_of_day,
        start_time=start_time,
        end_time=end_time,
        category=category,
        priority=priority,
        reminder_time=request.form.get("reminder_time", ""),
        repeat_rule=request.form.get("repeat_rule", "none"),
        notes=request.form.get("notes", ""),
        linked_task_id=linked_task_id,
        linked_timetable_id=tt_id,
    )
    db.session.add(item)
    db.session.commit()
    flash("Activity added to My Day.", "success")
    return redirect(url_for("my_day.index", date=act_date))


@my_day_bp.route("/<int:item_id>/status", methods=["POST"])
@login_required
def update_status(item_id: int):
    item = MyDayActivity.query.filter_by(id=item_id, user_id=current_user.id).first_or_404()
    new_status = request.form.get("status", "completed")
    if new_status not in ("pending", "completed", "skipped", "postponed", "rescheduled"):
        new_status = "completed"
    item.status = new_status

    if new_status == "postponed":
        next_day = (date.fromisoformat(item.activity_date) + timedelta(days=1)).isoformat()
        item.activity_date = next_day
        item.status = "rescheduled"

    # Keep linked task / timetable synchronized without duplication
    if item.linked_task_id and new_status == "completed":
        t = Task.query.filter_by(id=item.linked_task_id, user_id=current_user.id).first()
        if t:
            t.status = "completed"
    if item.linked_timetable_id:
        tt = TimetableEntry.query.filter_by(id=item.linked_timetable_id, user_id=current_user.id).first()
        if tt:
            tt.status = item.status
            tt.activity_date = item.activity_date

    db.session.commit()
    flash(f"Activity marked as {item.status}.", "success")
    return redirect(url_for("my_day.index", date=item.activity_date))


@my_day_bp.route("/<int:item_id>/edit", methods=["POST"])
@login_required
def edit_activity(item_id: int):
    item = MyDayActivity.query.filter_by(id=item_id, user_id=current_user.id).first_or_404()
    item.title = (request.form.get("title") or item.title).strip()
    item.time_of_day = request.form.get("time_of_day", item.time_of_day)
    item.start_time = request.form.get("start_time", item.start_time)
    item.end_time = request.form.get("end_time", item.end_time)
    item.category = request.form.get("category", item.category)
    item.priority = request.form.get("priority", item.priority)
    item.notes = request.form.get("notes", item.notes)
    if request.form.get("activity_date"):
        item.activity_date = request.form.get("activity_date")
    db.session.commit()
    flash("Activity updated.", "success")
    return redirect(url_for("my_day.index", date=item.activity_date))


@my_day_bp.route("/<int:item_id>/delete", methods=["POST"])
@login_required
def delete_activity(item_id: int):
    item = MyDayActivity.query.filter_by(id=item_id, user_id=current_user.id).first_or_404()
    d = item.activity_date
    db.session.delete(item)
    db.session.commit()
    flash("Activity removed.", "info")
    return redirect(url_for("my_day.index", date=d))


@my_day_bp.route("/submit-day", methods=["POST"])
@login_required
def submit_day():
    """Submit and archive today's complete summary into Forever Calendar History."""
    target_date = get_local_date_str(current_user, request.form.get("summary_date"))

    my_day_items = MyDayActivity.query.filter_by(user_id=current_user.id, activity_date=target_date).all()
    my_day_done = sum(1 for i in my_day_items if i.status == "completed")
    tasks_done = Task.query.filter_by(user_id=current_user.id, due_date=target_date, status="completed").count()

    meals = MealLog.query.filter_by(user_id=current_user.id, log_date=target_date).all()
    kcal = round(sum(float(m.calories or 0) for m in meals), 1)
    pro = round(sum(float(m.protein_g or 0) for m in meals), 1)
    carbs = round(sum(float(m.carbs_g or 0) for m in meals), 1)
    fat = round(sum(float(m.fat_g or 0) for m in meals), 1)
    water = sum(w.amount_ml for w in WaterLog.query.filter_by(user_id=current_user.id, log_date=target_date).all())
    ex_mins = sum(e.duration_minutes for e in ExerciseLog.query.filter_by(user_id=current_user.id, log_date=target_date).all())
    sl = SleepRecord.query.filter_by(user_id=current_user.id, sleep_date=target_date).first()
    sleep_hrs = sl.duration_hours if sl else 0.0
    habits_done = HabitLog.query.filter_by(user_id=current_user.id, log_date=target_date, completed=True).count()

    sub = DailySubmission.query.filter_by(user_id=current_user.id, summary_date=target_date).first()
    if not sub:
        sub = DailySubmission(user_id=current_user.id, summary_date=target_date)
        db.session.add(sub)

    sub.my_day_completed = my_day_done
    sub.my_day_total = len(my_day_items)
    sub.tasks_completed = tasks_done
    sub.calories_total = kcal
    sub.protein_total = pro
    sub.carbs_total = carbs
    sub.fat_total = fat
    sub.water_ml = water
    sub.exercise_minutes = ex_mins
    sub.sleep_hours = sleep_hrs
    sub.habits_completed = habits_done
    sub.summary_json = json.dumps(
        {
            "meals": [{"name": m.food_name, "category": m.meal_category, "kcal": m.calories} for m in meals],
            "activities": [{"title": a.title, "status": a.status} for a in my_day_items],
        }
    )
    db.session.commit()
    flash(f"Day {target_date} archived to Forever Calendar History!", "success")
    return redirect(url_for("my_day.index", date=target_date))


@my_day_bp.route("/history")
@login_required
def history_api():
    year = request.args.get("year")
    q = DailySubmission.query.filter_by(user_id=current_user.id)
    if year and len(year) == 4:
        q = q.filter(DailySubmission.summary_date.startswith(year))
    rows = q.order_by(DailySubmission.summary_date.desc()).all()
    return jsonify(
        {
            "history": [
                {
                    "date": r.summary_date,
                    "my_day": f"{r.my_day_completed}/{r.my_day_total}",
                    "tasks_completed": r.tasks_completed,
                    "calories": r.calories_total,
                    "protein": r.protein_total,
                    "water_ml": r.water_ml,
                    "exercise_minutes": r.exercise_minutes,
                    "sleep_hours": r.sleep_hours,
                    "habits_completed": r.habits_completed,
                }
                for r in rows
            ]
        }
    )
