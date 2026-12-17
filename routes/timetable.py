"""Smart Timetable & Calendar: Day/Week/Month views, conflict detection, free time, ICS export."""
from __future__ import annotations

import calendar
from datetime import date, timedelta

from flask import Blueprint, Response, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from database import db
from models.academic import Subject
from models.growth import Goal
from models.planning import Task, TimetableEntry
from services.ai_service import find_free_slots
from services.date_utils import get_local_date_str
from services.export_service import build_timetable_ics

timetable_bp = Blueprint("timetable", __name__, url_prefix="/timetable")


def _detect_conflicts(user_id: int, target_date: str, start_time: str, end_time: str, exclude_id: int | None = None) -> list[TimetableEntry]:
    existing = TimetableEntry.query.filter_by(user_id=user_id, activity_date=target_date).all()
    conflicts = []
    for item in existing:
        if exclude_id and item.id == exclude_id:
            continue
        if start_time < item.end_time and end_time > item.start_time:
            conflicts.append(item)
    return conflicts


@timetable_bp.route("/")
@login_required
def index():
    selected_date = get_local_date_str(current_user)
    view_mode = request.args.get("view", "week")
    ref = date.fromisoformat(selected_date)

    if view_mode == "day":
        start_d, end_d = ref, ref
    elif view_mode == "month":
        start_d = ref.replace(day=1)
        last_day = calendar.monthrange(ref.year, ref.month)[1]
        end_d = ref.replace(day=last_day)
    else:
        start_d = ref - timedelta(days=ref.weekday())
        end_d = start_d + timedelta(days=6)

    entries = (
        TimetableEntry.query.filter(
            TimetableEntry.user_id == current_user.id,
            TimetableEntry.activity_date >= start_d.isoformat(),
            TimetableEntry.activity_date <= end_d.isoformat(),
        )
        .order_by(TimetableEntry.activity_date.asc(), TimetableEntry.start_time.asc())
        .all()
    )

    # Identify overlaps inside the fetched window
    overlap_ids: set[int] = set()
    by_day: dict[str, list[TimetableEntry]] = {}
    for e in entries:
        by_day.setdefault(e.activity_date, []).append(e)
    for day_list in by_day.values():
        for i in range(len(day_list)):
            for j in range(i + 1, len(day_list)):
                if day_list[i].start_time < day_list[j].end_time and day_list[i].end_time > day_list[j].start_time:
                    overlap_ids.add(day_list[i].id)
                    overlap_ids.add(day_list[j].id)

    free_slots = find_free_slots(current_user.id, selected_date)
    tasks = Task.query.filter(Task.user_id == current_user.id, Task.status != "completed").all()
    subjects = Subject.query.filter_by(user_id=current_user.id).all()
    goals = Goal.query.filter_by(user_id=current_user.id, status="active").all()

    return render_template(
        "timetable.html",
        selected_date=selected_date,
        view_mode=view_mode,
        start_d=start_d.isoformat(),
        end_d=end_d.isoformat(),
        entries=entries,
        by_day=by_day,
        overlap_ids=overlap_ids,
        free_slots=free_slots,
        tasks=tasks,
        subjects=subjects,
        goals=goals,
    )


@timetable_bp.route("/add", methods=["POST"])
@login_required
def add_entry():
    title = (request.form.get("title") or "").strip()
    act_date = request.form.get("activity_date") or get_local_date_str(current_user)
    start_time = request.form.get("start_time") or "09:00"
    end_time = request.form.get("end_time") or "10:00"

    if not title:
        flash("Activity title is required.", "danger")
        return redirect(url_for("timetable.index", date=act_date))
    if end_time <= start_time:
        flash("End time must be after start time.", "danger")
        return redirect(url_for("timetable.index", date=act_date))

    conflicts = _detect_conflicts(current_user.id, act_date, start_time, end_time)
    if conflicts:
        names = ", ".join(c.title for c in conflicts)
        flash(f"Schedule overlap warning: overlaps with {names}. Block saved — adjust if unintended.", "warning")

    entry = TimetableEntry(
        user_id=current_user.id,
        title=title,
        description=request.form.get("description", ""),
        activity_date=act_date,
        start_time=start_time,
        end_time=end_time,
        category=request.form.get("category", "Personal"),
        block_type=request.form.get("block_type", "personal"),
        repeat_rule=request.form.get("repeat_rule", "none"),
        color=request.form.get("color", "#6366f1"),
        is_fixed=request.form.get("is_fixed") == "on",
        linked_task_id=request.form.get("linked_task_id", type=int),
        linked_subject_id=request.form.get("linked_subject_id", type=int),
        linked_goal_id=request.form.get("linked_goal_id", type=int),
    )
    db.session.add(entry)
    db.session.commit()
    if not conflicts:
        flash("Time block scheduled.", "success")
    return redirect(url_for("timetable.index", date=act_date))


@timetable_bp.route("/<int:entry_id>/move", methods=["POST"])
@login_required
def move_entry(entry_id: int):
    """Drag-and-drop / quick reschedule endpoint."""
    entry = TimetableEntry.query.filter_by(id=entry_id, user_id=current_user.id).first_or_404()
    data = request.get_json(silent=True) or request.form
    new_date = data.get("activity_date", entry.activity_date)
    new_start = data.get("start_time", entry.start_time)
    new_end = data.get("end_time", entry.end_time)
    conflicts = _detect_conflicts(current_user.id, new_date, new_start, new_end, exclude_id=entry.id)
    entry.activity_date = new_date
    entry.start_time = new_start
    entry.end_time = new_end
    if entry.linked_task_id:
        t = Task.query.filter_by(id=entry.linked_task_id, user_id=current_user.id).first()
        if t:
            t.due_date = new_date
            t.due_time = new_start
    db.session.commit()
    return jsonify({"ok": True, "has_conflict": len(conflicts) > 0})


@timetable_bp.route("/<int:entry_id>/delete", methods=["POST"])
@login_required
def delete_entry(entry_id: int):
    entry = TimetableEntry.query.filter_by(id=entry_id, user_id=current_user.id).first_or_404()
    d = entry.activity_date
    db.session.delete(entry)
    db.session.commit()
    flash("Timetable entry deleted.", "info")
    return redirect(url_for("timetable.index", date=d))


@timetable_bp.route("/export.ics")
@login_required
def export_ics():
    ics_text = build_timetable_ics(current_user)
    return Response(
        ics_text,
        mimetype="text/calendar",
        headers={"Content-Disposition": "attachment; filename=smartlife_timetable.ics"},
    )
