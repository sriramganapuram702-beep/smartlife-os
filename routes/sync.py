"""Dual-Tier Persistence & Auto-Hydration Sync API."""
from __future__ import annotations

import json

from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required

from database import db
from models.growth import UserSyncSnapshot
from models.planning import DailySubmission, Task
from models.user import utcnow
from models.wellness import ExerciseLog, MealLog, WaterLog
from services.date_utils import get_local_date_str

sync_bp = Blueprint("sync", __name__, url_prefix="/api/sync")


@sync_bp.route("/hydrate", methods=["GET"])
@login_required
def hydrate():
    """Return authoritative user-scoped DB state + profile + snapshot for client localStorage hydration."""
    today_str = get_local_date_str(current_user)
    meals_today = MealLog.query.filter_by(user_id=current_user.id, log_date=today_str).all()
    water_today = sum(w.amount_ml for w in WaterLog.query.filter_by(user_id=current_user.id, log_date=today_str).all())
    ex_mins = sum(e.duration_minutes for e in ExerciseLog.query.filter_by(user_id=current_user.id, log_date=today_str).all())
    snap = UserSyncSnapshot.query.filter_by(user_id=current_user.id).first()

    try:
        snapshot_data = json.loads(snap.snapshot_json) if snap and snap.snapshot_json else {}
    except Exception:
        snapshot_data = {}

    return jsonify(
        {
            "ok": True,
            "user_id": current_user.id,
            "local_date": today_str,
            "profile": current_user.to_profile_dict(),
            "today": {
                "meals_count": len(meals_today),
                "calories": round(sum(float(m.calories or 0) for m in meals_today), 1),
                "protein_g": round(sum(float(m.protein_g or 0) for m in meals_today), 1),
                "water_ml": water_today,
                "exercise_minutes": ex_mins,
                "tasks_pending": Task.query.filter(
                    Task.user_id == current_user.id, Task.status != "completed"
                ).count(),
            },
            "snapshot": snapshot_data,
            "archived_days": DailySubmission.query.filter_by(user_id=current_user.id).count(),
        }
    )


@sync_bp.route("/state", methods=["POST"])
@login_required
def save_state():
    """
    Merge-update user snapshot cleanly without overwriting existing keys or other modules' records.
    """
    data = request.get_json(silent=True) or {}
    snap = UserSyncSnapshot.query.filter_by(user_id=current_user.id).first()
    if not snap:
        snap = UserSyncSnapshot(user_id=current_user.id, snapshot_json="{}")
        db.session.add(snap)

    try:
        current_state = json.loads(snap.snapshot_json or "{}")
    except Exception:
        current_state = {}

    if isinstance(data.get("patch"), dict):
        for k, v in data["patch"].items():
            current_state[k] = v
    snap.snapshot_json = json.dumps(current_state)
    snap.updated_at = utcnow()
    db.session.commit()
    return jsonify({"ok": True, "updated_at": snap.updated_at.isoformat()})
