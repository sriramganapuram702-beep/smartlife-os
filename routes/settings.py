"""User Profile, Preferences, Data Export (JSON/CSV), Password Change, and Account Deletion."""
from __future__ import annotations

import json

from flask import Blueprint, Response, flash, jsonify, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, logout_user

from database import db
from models.user import UserPreference
from services.export_service import build_user_export_csv, build_user_export_json

settings_bp = Blueprint("settings", __name__, url_prefix="/settings")


@settings_bp.route("/", methods=["GET", "POST"])
@login_required
def index():
    pref = current_user.preferences or UserPreference(user_id=current_user.id)
    if request.method == "POST":
        action = request.form.get("action", "profile")
        if action == "profile":
            current_user.full_name = (request.form.get("full_name") or current_user.full_name).strip()
            user_type = request.form.get("user_type", current_user.user_type)
            if user_type in ("student", "general"):
                current_user.user_type = user_type
            current_user.bio = request.form.get("bio", "")
            current_user.timezone_name = request.form.get("timezone_name", current_user.timezone_name) or "Asia/Kolkata"
            current_user.daily_calorie_target = max(1000, min(6000, int(request.form.get("daily_calorie_target", current_user.daily_calorie_target))))
            current_user.daily_protein_target = max(25, min(300, int(request.form.get("daily_protein_target", current_user.daily_protein_target))))
            current_user.daily_water_target_ml = max(500, min(8000, int(request.form.get("daily_water_target_ml", current_user.daily_water_target_ml))))
            current_user.daily_exercise_target_minutes = max(10, min(300, int(request.form.get("daily_exercise_target_minutes", current_user.daily_exercise_target_minutes))))
            current_user.daily_sleep_target_hours = max(4.0, min(14.0, float(request.form.get("daily_sleep_target_hours", current_user.daily_sleep_target_hours))))
            current_user.daily_study_target_hours = max(0.5, min(16.0, float(request.form.get("daily_study_target_hours", current_user.daily_study_target_hours))))
            db.session.commit()
            flash("Profile & daily targets saved permanently.", "success")
        elif action == "preferences":
            pref.theme = request.form.get("theme", "light") if request.form.get("theme") in ("light", "dark") else "light"
            pref.time_format = request.form.get("time_format", "12h")
            pref.date_format = request.form.get("date_format", "YYYY-MM-DD")
            pref.week_start = request.form.get("week_start", "monday")
            pref.email_notifications = request.form.get("email_notifications") == "on"
            pref.browser_notifications = request.form.get("browser_notifications") == "on"
            pref.reminder_lead_minutes = int(request.form.get("reminder_lead_minutes", 15) or 15)
            pref.privacy_hide_journal_preview = request.form.get("privacy_hide_journal_preview") == "on"
            raw_cats = request.form.get("custom_categories", "").strip()
            cats = [c.strip() for c in raw_cats.split(",") if c.strip()][:20]
            pref.custom_categories_json = json.dumps(cats)
            db.session.add(pref)
            db.session.commit()
            flash("Preferences updated.", "success")
        elif action == "password":
            curr = request.form.get("current_password") or ""
            new_pw = request.form.get("new_password") or ""
            confirm_pw = request.form.get("confirm_password") or ""
            if not current_user.check_password(curr):
                flash("Current password is incorrect.", "danger")
                return redirect(url_for("settings.index"))
            if len(new_pw) < 8 or new_pw != confirm_pw:
                flash("New passwords must match and be at least 8 characters.", "danger")
                return redirect(url_for("settings.index"))
            current_user.set_password(new_pw)
            db.session.commit()
            flash("Password changed successfully.", "success")
        return redirect(url_for("settings.index"))

    try:
        custom_cats = ", ".join(json.loads(pref.custom_categories_json or "[]"))
    except Exception:
        custom_cats = ""

    return render_template("settings.html", pref=pref, custom_cats=custom_cats)


@settings_bp.route("/api/theme", methods=["POST"])
@login_required
def toggle_theme():
    data = request.get_json(silent=True) or {}
    theme = data.get("theme", "light")
    if theme not in ("light", "dark"):
        theme = "light"
    pref = current_user.preferences or UserPreference(user_id=current_user.id)
    pref.theme = theme
    db.session.add(pref)
    db.session.commit()
    return jsonify({"ok": True, "theme": theme})


@settings_bp.route("/export/json")
@login_required
def export_json():
    payload = build_user_export_json(current_user)
    return Response(
        json.dumps(payload, indent=2),
        mimetype="application/json",
        headers={"Content-Disposition": "attachment; filename=smartlife_export.json"},
    )


@settings_bp.route("/export/csv")
@login_required
def export_csv():
    csv_text = build_user_export_csv(current_user)
    return Response(
        csv_text,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=smartlife_export.csv"},
    )


@settings_bp.route("/delete-account", methods=["POST"])
@login_required
def delete_account():
    confirm_email = (request.form.get("confirm_email") or "").strip().lower()
    if confirm_email != current_user.email:
        flash("Confirmation email did not match your account email.", "danger")
        return redirect(url_for("settings.index"))
    user = current_user._get_current_object()
    logout_user()
    session.clear()
    db.session.delete(user)
    db.session.commit()
    flash("Your account and all personal records have been permanently deleted.", "info")
    return redirect(url_for("main.landing"))
