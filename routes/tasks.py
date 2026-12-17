"""Advanced Task Management routes: CRUD, views, subtasks, dependencies, recurrence, bulk, smart reschedule."""
from __future__ import annotations

from datetime import date, timedelta

from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from database import db
from models.academic import Subject
from models.growth import Goal
from models.planning import Subtask, Task, TaskDependency, TaskHistory
from models.user import utcnow
from services.ai_service import find_free_slots
from services.date_utils import get_local_date_str
from services.notification_service import evaluate_achievements

tasks_bp = Blueprint("tasks", __name__, url_prefix="/tasks")


def _spawn_recurring_task(task: Task) -> None:
    if task.repeat_rule not in ("daily", "weekly", "monthly") or not task.due_date:
        return
    delta = {"daily": 1, "weekly": 7, "monthly": 30}[task.repeat_rule]
    next_due = (date.fromisoformat(task.due_date) + timedelta(days=delta)).isoformat()
    clone = Task(
        user_id=task.user_id,
        title=task.title,
        description=task.description,
        category=task.category,
        priority=task.priority,
        start_date=next_due,
        due_date=next_due,
        due_time=task.due_time,
        estimated_minutes=task.estimated_minutes,
        status="pending",
        repeat_rule=task.repeat_rule,
        notes=task.notes,
        subject_id=task.subject_id,
        goal_id=task.goal_id,
    )
    db.session.add(clone)


@tasks_bp.route("/")
@login_required
def index():
    today_str = get_local_date_str(current_user)
    view = request.args.get("view", "all")
    search = (request.args.get("q") or "").strip().lower()
    category_filter = (request.args.get("category") or "").strip()
    priority_filter = (request.args.get("priority") or "").strip()
    sort_by = request.args.get("sort", "due_date")

    q = Task.query.filter_by(user_id=current_user.id)
    if view == "today":
        q = q.filter(Task.due_date == today_str)
    elif view == "upcoming":
        q = q.filter(Task.due_date > today_str, Task.status != "completed")
    elif view == "overdue":
        q = q.filter(Task.due_date < today_str, Task.status != "completed")
    elif view == "completed":
        q = q.filter(Task.status == "completed")
    elif view == "pending":
        q = q.filter(Task.status.in_(["pending", "in_progress", "postponed"]))

    if category_filter:
        q = q.filter(Task.category == category_filter)
    if priority_filter:
        q = q.filter(Task.priority == priority_filter)

    tasks = q.all()
    if search:
        tasks = [t for t in tasks if search in t.title.lower() or search in (t.description or "").lower()]

    priority_rank = {"urgent": 0, "high": 1, "medium": 2, "low": 3}
    if sort_by == "priority":
        tasks.sort(key=lambda t: (priority_rank.get(t.priority, 2), t.due_date or "9999-12-31"))
    elif sort_by == "created":
        tasks.sort(key=lambda t: t.created_at, reverse=True)
    else:
        tasks.sort(key=lambda t: (t.due_date or "9999-12-31", priority_rank.get(t.priority, 2)))

    all_tasks = Task.query.filter_by(user_id=current_user.id).all()
    stats = {
        "all": len(all_tasks),
        "today": sum(1 for t in all_tasks if t.due_date == today_str),
        "overdue": sum(1 for t in all_tasks if t.due_date and t.due_date < today_str and t.status != "completed"),
        "completed": sum(1 for t in all_tasks if t.status == "completed"),
        "pending": sum(1 for t in all_tasks if t.status != "completed"),
    }

    subjects = Subject.query.filter_by(user_id=current_user.id).all()
    goals = Goal.query.filter_by(user_id=current_user.id, status="active").all()
    free_slots_today = find_free_slots(current_user.id, today_str)
    deps = TaskDependency.query.filter_by(user_id=current_user.id).all()
    dep_map = {}
    for d in deps:
        dep_map.setdefault(d.task_id, []).append(d.depends_on_task_id)

    return render_template(
        "tasks.html",
        tasks=tasks,
        all_tasks=all_tasks,
        today_str=today_str,
        view=view,
        stats=stats,
        subjects=subjects,
        goals=goals,
        free_slots_today=free_slots_today,
        dep_map=dep_map,
    )


@tasks_bp.route("/create", methods=["POST"])
@login_required
def create_task():
    title = (request.form.get("title") or "").strip()
    if not title:
        flash("Task title is required.", "danger")
        return redirect(url_for("tasks.index"))

    task = Task(
        user_id=current_user.id,
        title=title,
        description=request.form.get("description", ""),
        category=request.form.get("category", "General"),
        priority=request.form.get("priority", "medium"),
        start_date=request.form.get("start_date") or get_local_date_str(current_user),
        due_date=request.form.get("due_date") or get_local_date_str(current_user),
        due_time=request.form.get("due_time", ""),
        estimated_minutes=max(5, int(request.form.get("estimated_minutes", 30) or 30)),
        repeat_rule=request.form.get("repeat_rule", "none"),
        reminder_time=request.form.get("reminder_time", ""),
        attachment_note=request.form.get("attachment_note", ""),
        notes=request.form.get("notes", ""),
        subject_id=request.form.get("subject_id", type=int),
        goal_id=request.form.get("goal_id", type=int),
    )
    db.session.add(task)
    db.session.flush()
    db.session.add(
        TaskHistory(task_id=task.id, user_id=current_user.id, event_type="created", new_value=task.status)
    )
    dep_id = request.form.get("depends_on_task_id", type=int)
    if dep_id and Task.query.filter_by(id=dep_id, user_id=current_user.id).first():
        db.session.add(TaskDependency(task_id=task.id, depends_on_task_id=dep_id, user_id=current_user.id))

    db.session.commit()
    flash("Task created.", "success")
    return redirect(url_for("tasks.index"))


@tasks_bp.route("/<int:task_id>/edit", methods=["POST"])
@login_required
def edit_task(task_id: int):
    task = Task.query.filter_by(id=task_id, user_id=current_user.id).first_or_404()
    old_due = task.due_date
    task.title = (request.form.get("title") or task.title).strip()
    task.description = request.form.get("description", task.description)
    task.category = request.form.get("category", task.category)
    task.priority = request.form.get("priority", task.priority)
    task.due_date = request.form.get("due_date") or task.due_date
    task.due_time = request.form.get("due_time", task.due_time)
    task.estimated_minutes = max(5, int(request.form.get("estimated_minutes", task.estimated_minutes) or 30))
    task.actual_minutes = max(0, int(request.form.get("actual_minutes", task.actual_minutes) or 0))
    task.notes = request.form.get("notes", task.notes)
    if old_due != task.due_date:
        db.session.add(
            TaskHistory(
                task_id=task.id,
                user_id=current_user.id,
                event_type="rescheduled",
                old_value=old_due or "",
                new_value=task.due_date or "",
            )
        )
    db.session.commit()
    flash("Task updated.", "success")
    return redirect(url_for("tasks.index"))


@tasks_bp.route("/<int:task_id>/status", methods=["POST"])
@login_required
def update_status(task_id: int):
    task = Task.query.filter_by(id=task_id, user_id=current_user.id).first_or_404()
    new_status = request.form.get("status", "completed")
    if new_status not in ("pending", "in_progress", "completed", "skipped", "postponed"):
        new_status = "completed"

    old_status = task.status
    task.status = new_status
    if new_status == "completed":
        task.completed_at = utcnow()
        if task.actual_minutes == 0:
            task.actual_minutes = task.estimated_minutes
        _spawn_recurring_task(task)
    elif new_status == "postponed":
        task.postpone_count += 1
        if task.due_date:
            task.due_date = (date.fromisoformat(task.due_date) + timedelta(days=1)).isoformat()

    db.session.add(
        TaskHistory(
            task_id=task.id,
            user_id=current_user.id,
            event_type="status_change",
            old_value=old_status,
            new_value=new_status,
        )
    )
    db.session.commit()
    evaluate_achievements(current_user.id, get_local_date_str(current_user))
    if request.is_json:
        return jsonify({"ok": True, "status": task.status})
    flash(f"Task marked as {new_status}.", "success")
    return redirect(url_for("tasks.index"))


@tasks_bp.route("/<int:task_id>/duplicate", methods=["POST"])
@login_required
def duplicate_task(task_id: int):
    orig = Task.query.filter_by(id=task_id, user_id=current_user.id).first_or_404()
    copy = Task(
        user_id=current_user.id,
        title=f"{orig.title} (Copy)",
        description=orig.description,
        category=orig.category,
        priority=orig.priority,
        start_date=orig.start_date,
        due_date=orig.due_date,
        due_time=orig.due_time,
        estimated_minutes=orig.estimated_minutes,
        repeat_rule=orig.repeat_rule,
        notes=orig.notes,
        subject_id=orig.subject_id,
        goal_id=orig.goal_id,
    )
    db.session.add(copy)
    db.session.commit()
    flash("Task duplicated.", "success")
    return redirect(url_for("tasks.index"))


@tasks_bp.route("/<int:task_id>/delete", methods=["POST"])
@login_required
def delete_task(task_id: int):
    task = Task.query.filter_by(id=task_id, user_id=current_user.id).first_or_404()
    db.session.delete(task)
    db.session.commit()
    flash("Task deleted.", "info")
    return redirect(url_for("tasks.index"))


@tasks_bp.route("/<int:task_id>/subtasks", methods=["POST"])
@login_required
def add_subtask(task_id: int):
    task = Task.query.filter_by(id=task_id, user_id=current_user.id).first_or_404()
    title = (request.form.get("title") or "").strip()
    if title:
        pos = Subtask.query.filter_by(task_id=task.id).count()
        db.session.add(Subtask(task_id=task.id, user_id=current_user.id, title=title, position=pos))
        db.session.commit()
    return redirect(url_for("tasks.index"))


@tasks_bp.route("/subtasks/<int:sub_id>/toggle", methods=["POST"])
@login_required
def toggle_subtask(sub_id: int):
    sub = Subtask.query.filter_by(id=sub_id, user_id=current_user.id).first_or_404()
    sub.is_completed = not sub.is_completed
    db.session.commit()
    return jsonify({"ok": True, "is_completed": sub.is_completed})


@tasks_bp.route("/bulk", methods=["POST"])
@login_required
def bulk_action():
    ids = request.form.getlist("task_ids", type=int)
    action = request.form.get("bulk_action", "")
    if not ids:
        flash("Select at least one task for bulk actions.", "warning")
        return redirect(url_for("tasks.index"))

    tasks = Task.query.filter(Task.user_id == current_user.id, Task.id.in_(ids)).all()
    for t in tasks:
        if action == "complete":
            t.status = "completed"
            t.completed_at = utcnow()
        elif action == "delete":
            db.session.delete(t)
        elif action == "postpone":
            t.postpone_count += 1
            if t.due_date:
                t.due_date = (date.fromisoformat(t.due_date) + timedelta(days=1)).isoformat()
    db.session.commit()
    flash(f"Bulk action '{action}' applied to {len(tasks)} task(s).", "success")
    return redirect(url_for("tasks.index"))
