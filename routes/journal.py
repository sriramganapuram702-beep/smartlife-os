"""Private Daily Reflection & Journal routes."""
from __future__ import annotations

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from database import db
from models.growth import JournalEntry
from services.date_utils import get_local_date_str

journal_bp = Blueprint("journal", __name__, url_prefix="/journal")


@journal_bp.route("/")
@login_required
def index():
    today_str = get_local_date_str(current_user)
    search = (request.args.get("q") or "").strip()
    q = JournalEntry.query.filter_by(user_id=current_user.id)
    if search:
        like = f"%{search}%"
        q = q.filter(
            (JournalEntry.accomplishments.ilike(like))
            | (JournalEntry.learned.ilike(like))
            | (JournalEntry.personal_notes.ilike(like))
        )
    entries = q.order_by(JournalEntry.entry_date.desc()).all()
    return render_template("journal.html", today_str=today_str, entries=entries, search=search)


@journal_bp.route("/save", methods=["POST"])
@login_required
def save():
    entry_id = request.form.get("entry_id", type=int)
    entry_date = get_local_date_str(current_user, request.form.get("entry_date"))

    if entry_id:
        entry = JournalEntry.query.filter_by(id=entry_id, user_id=current_user.id).first_or_404()
    else:
        entry = JournalEntry(user_id=current_user.id, entry_date=entry_date)
        db.session.add(entry)

    entry.entry_date = entry_date
    entry.accomplishments = request.form.get("accomplishments", "")
    entry.learned = request.form.get("learned", "")
    entry.important_events = request.form.get("important_events", "")
    entry.personal_notes = request.form.get("personal_notes", "")
    entry.tomorrow_priorities = request.form.get("tomorrow_priorities", "")
    entry.mood = request.form.get("mood", "Balanced")
    db.session.commit()
    flash("Journal reflection saved privately.", "success")
    return redirect(url_for("journal.index"))


@journal_bp.route("/<int:entry_id>/delete", methods=["POST"])
@login_required
def delete(entry_id: int):
    entry = JournalEntry.query.filter_by(id=entry_id, user_id=current_user.id).first_or_404()
    db.session.delete(entry)
    db.session.commit()
    flash("Journal entry deleted.", "info")
    return redirect(url_for("journal.index"))
