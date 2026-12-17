"""Auth-gated AI Life Assistant routes: Planner Page, Chatbot API, and Confirmed Schedule Apply."""
from __future__ import annotations

from flask import Blueprint, jsonify, render_template, request
from flask_login import current_user, login_required

from database import db
from models.planning import TimetableEntry
from services.ai_service import (
    answer_assistant_query,
    generate_schedule_suggestions,
    get_daily_recommendations_and_checklist,
)
from services.date_utils import get_local_date_str

ai_bp = Blueprint("ai_assistant", __name__, url_prefix="/ai")


@ai_bp.route("/")
@login_required
def index():
    today_str = get_local_date_str(current_user)
    plan = generate_schedule_suggestions(current_user, today_str)
    recs = get_daily_recommendations_and_checklist(current_user, today_str)
    return render_template("ai_assistant.html", today_str=today_str, plan=plan, recs=recs)


@ai_bp.route("/api/chat", methods=["POST"])
@login_required
def api_chat():
    """Auth-gated floating AI chatbot endpoint."""
    data = request.get_json(silent=True) or {}
    prompt_text = (data.get("message") or "").strip()
    target_date = get_local_date_str(current_user, data.get("date"))
    if not prompt_text:
        return jsonify({"ok": False, "error": "Message cannot be empty."}), 400
    response = answer_assistant_query(current_user, prompt_text, target_date)
    return jsonify({"ok": True, **response})


@ai_bp.route("/api/apply-schedule", methods=["POST"])
@login_required
def apply_schedule():
    """Apply AI-suggested blocks ONLY after explicit user confirmation."""
    data = request.get_json(silent=True) or {}
    if not data.get("confirmed"):
        return jsonify({"ok": False, "error": "Explicit user confirmation is required."}), 400
    blocks = data.get("blocks", [])
    created_count = 0
    for b in blocks:
        title = (b.get("title") or "").strip()
        act_date = b.get("activity_date") or get_local_date_str(current_user)
        start_time = b.get("start_time")
        end_time = b.get("end_time")
        if not title or not start_time or not end_time:
            continue
        db.session.add(
            TimetableEntry(
                user_id=current_user.id,
                title=title,
                activity_date=act_date,
                start_time=start_time,
                end_time=end_time,
                category=b.get("category", "General"),
                block_type=b.get("block_type", "task"),
                linked_task_id=b.get("linked_task_id"),
                description=b.get("reason", "AI-assisted schedule block"),
            )
        )
        created_count += 1
    db.session.commit()
    return jsonify({"ok": True, "created_count": created_count})
