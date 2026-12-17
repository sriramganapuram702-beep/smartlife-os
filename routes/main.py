"""Main routes: Landing page, Onboarding wizard, PWA assets, and health check."""
from __future__ import annotations

import json

from flask import Blueprint, flash, jsonify, redirect, render_template, request, send_from_directory, url_for
from flask_login import current_user, login_required

from database import db
from models.user import ActivityLog, UserPreference
from services.date_utils import ensure_user_defaults

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def landing():
    if current_user.is_authenticated:
        if not current_user.onboarding_completed:
            return redirect(url_for("main.onboarding"))
        return redirect(url_for("dashboard.index"))
    return render_template("landing.html")


@main_bp.route("/health")
def health():
    return jsonify({"status": "ok", "app": "SmartLife OS"})


@main_bp.route("/manifest.webmanifest")
def pwa_manifest():
    return send_from_directory("static", "manifest.webmanifest", mimetype="application/manifest+json")


@main_bp.route("/sw.js")
def service_worker():
    resp = send_from_directory("static", "sw.js", mimetype="application/javascript")
    resp.headers["Service-Worker-Allowed"] = "/"
    return resp


@main_bp.route("/onboarding", methods=["GET", "POST"])
@login_required
def onboarding():
    ensure_user_defaults(current_user)
    if request.method == "POST":
        user_type = request.form.get("user_type", current_user.user_type)
        if user_type not in ("student", "general"):
            user_type = "general"
        current_user.user_type = user_type
        current_user.timezone_name = request.form.get("timezone_name", "Asia/Kolkata").strip() or "Asia/Kolkata"
        current_user.daily_calorie_target = max(1000, min(6000, int(request.form.get("daily_calorie_target", 2000))))
        current_user.daily_protein_target = max(25, min(300, int(request.form.get("daily_protein_target", 75))))
        current_user.daily_water_target_ml = max(500, min(8000, int(request.form.get("daily_water_target_ml", 2500))))
        current_user.daily_exercise_target_minutes = max(10, min(300, int(request.form.get("daily_exercise_target_minutes", 30))))
        current_user.daily_sleep_target_hours = max(4.0, min(14.0, float(request.form.get("daily_sleep_target_hours", 8.0))))
        current_user.daily_study_target_hours = max(0.5, min(16.0, float(request.form.get("daily_study_target_hours", 3.0))))
        current_user.onboarding_completed = True

        pref = current_user.preferences or UserPreference(user_id=current_user.id)
        pref.theme = request.form.get("theme", "light") if request.form.get("theme") in ("light", "dark") else "light"
        raw_cats = request.form.get("custom_categories", "").strip()
        if raw_cats:
            cats = [c.strip() for c in raw_cats.split(",") if c.strip()][:15]
            pref.custom_categories_json = json.dumps(cats)
        db.session.add(pref)
        db.session.add(
            ActivityLog(
                user_id=current_user.id,
                action="onboarding_completed",
                module="onboarding",
                summary=f"Completed personal setup in {user_type} mode.",
            )
        )
        db.session.commit()
        flash("Welcome to SmartLife OS! Your personal ecosystem is ready.", "success")
        return redirect(url_for("dashboard.index"))

    return render_template("onboarding.html")
