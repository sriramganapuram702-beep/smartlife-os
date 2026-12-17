"""Smart Reminder System & Notification Center routes."""
from __future__ import annotations

from datetime import timedelta

from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from database import db
from models.growth import Notification, Reminder
from models.user import utcnow
from services.date_utils import get_local_date_str, get_local_time_str
from services.notification_service import check_due_reminders

reminders_bp = Blueprint("reminders", __name__)


@reminders_bp.route("/reminders")
@login_required
def index():
    today_str = get_local_date_str(current_user)
    now_time = get_local_time_str(current_user)
    check_due_reminders(current_user.id, today_str, now_time)

    reminders = (
        Reminder.query.filter_by(user_id=current_user.id)
        .order_by(Reminder.remind_date.asc(), Reminder.remind_time.asc())
        .all()
    )
    notifications = (
        Notification.query.filter_by(user_id=current_user.id)
        .order_by(Notification.created_at.desc())
        .limit(30)
        .all()
    )
    return render_template(
        "reminders.html",
        today_str=today_str,
        reminders=reminders,
        notifications=notifications,
    )


@reminders_bp.route("/reminders/create", methods=["POST"])
@login_required
def create():
    title = (request.form.get("title") or "").strip()
    if not title:
        flash("Reminder title is required.", "danger")
        return redirect(url_for("reminders.index"))

    rem = Reminder(
        user_id=current_user.id,
        title=title,
        category=request.form.get("category", "personal"),
        remind_date=request.form.get("remind_date") or get_local_date_str(current_user),
        remind_time=request.form.get("remind_time") or "09:00",
        repeat_rule=request.form.get("repeat_rule", "none"),
        is_enabled=True,
        notes=request.form.get("notes", ""),
    )
    db.session.add(rem)
    db.session.commit()
    flash("Reminder scheduled.", "success")
    return redirect(url_for("reminders.index"))


@reminders_bp.route("/reminders/<int:rem_id>/toggle", methods=["POST"])
@login_required
def toggle(rem_id: int):
    rem = Reminder.query.filter_by(id=rem_id, user_id=current_user.id).first_or_404()
    rem.is_enabled = not rem.is_enabled
    db.session.commit()
    return redirect(url_for("reminders.index"))


@reminders_bp.route("/reminders/<int:rem_id>/snooze", methods=["POST"])
@login_required
def snooze(rem_id: int):
    rem = Reminder.query.filter_by(id=rem_id, user_id=current_user.id).first_or_404()
    mins = int(request.form.get("minutes", 15) or 15)
    rem.snoozed_until = utcnow() + timedelta(minutes=mins)
    db.session.commit()
    flash(f"Reminder snoozed for {mins} minutes.", "info")
    return redirect(url_for("reminders.index"))


@reminders_bp.route("/reminders/<int:rem_id>/delete", methods=["POST"])
@login_required
def delete(rem_id: int):
    rem = Reminder.query.filter_by(id=rem_id, user_id=current_user.id).first_or_404()
    db.session.delete(rem)
    db.session.commit()
    flash("Reminder deleted.", "info")
    return redirect(url_for("reminders.index"))


@reminders_bp.route("/api/notifications")
@login_required
def api_notifications():
    today_str = get_local_date_str(current_user)
    now_time = get_local_time_str(current_user)
    check_due_reminders(current_user.id, today_str, now_time)
    items = (
        Notification.query.filter_by(user_id=current_user.id)
        .order_by(Notification.created_at.desc())
        .limit(15)
        .all()
    )
    unread = sum(1 for n in items if not n.is_read)
    return jsonify(
        {
            "unread_count": unread,
            "notifications": [
                {
                    "id": n.id,
                    "title": n.title,
                    "message": n.message,
                    "category": n.category,
                    "link_url": n.link_url,
                    "is_read": n.is_read,
                    "created_at": n.created_at.strftime("%Y-%m-%d %H:%M"),
                }
                for n in items
            ],
        }
    )


@reminders_bp.route("/api/notifications/mark-read", methods=["POST"])
@login_required
def mark_notifications_read():
    Notification.query.filter_by(user_id=current_user.id, is_read=False).update({"is_read": True})
    db.session.commit()
    return jsonify({"ok": True})
