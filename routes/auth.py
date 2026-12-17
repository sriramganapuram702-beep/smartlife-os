"""Authentication routes: Registration, Email OTP Verification, Login, Logout, Password Reset."""
from __future__ import annotations

import time
from collections import defaultdict

from flask import Blueprint, flash, jsonify, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, login_user, logout_user

from database import db
from models.user import ActivityLog, User, utcnow
from services.date_utils import ensure_user_defaults
from services.otp_service import issue_otp, verify_otp

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")

# Lightweight in-memory rate limit bucket (per IP + endpoint)
_RATE_BUCKETS: dict[str, list[float]] = defaultdict(list)


def _is_rate_limited(bucket_key: str, max_hits: int = 15, window_sec: int = 300) -> bool:
    now = time.time()
    recent = [t for t in _RATE_BUCKETS[bucket_key] if now - t < window_sec]
    _RATE_BUCKETS[bucket_key] = recent
    if len(recent) >= max_hits:
        return True
    recent.append(now)
    return False


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    if request.method == "POST":
        if _is_rate_limited(f"reg:{request.remote_addr}", max_hits=12, window_sec=300):
            flash("Too many registration attempts. Please wait a few minutes.", "warning")
            return render_template("auth/register.html"), 429

        full_name = (request.form.get("full_name") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        confirm_password = request.form.get("confirm_password") or ""
        user_type = (request.form.get("user_type") or "general").strip().lower()

        if len(full_name) < 2:
            flash("Please enter your full name (at least 2 characters).", "danger")
            return render_template("auth/register.html"), 400
        if "@" not in email or "." not in email.split("@")[-1]:
            flash("Please enter a valid email address.", "danger")
            return render_template("auth/register.html"), 400
        if len(password) < 8:
            flash("Password must be at least 8 characters long.", "danger")
            return render_template("auth/register.html"), 400
        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("auth/register.html"), 400
        if user_type not in ("student", "general"):
            user_type = "general"

        existing = User.query.filter_by(email=email).first()
        if existing and existing.is_verified:
            flash("An account with this email already exists. Please sign in.", "warning")
            return redirect(url_for("auth.login"))

        if existing and not existing.is_verified:
            user = existing
            user.full_name = full_name
            user.user_type = user_type
            user.set_password(password)
        else:
            user = User(
                full_name=full_name,
                email=email,
                user_type=user_type,
                is_verified=False,
                onboarding_completed=False,
            )
            user.set_password(password)
            db.session.add(user)
        db.session.commit()
        ensure_user_defaults(user)

        otp_res = issue_otp(user, purpose="register")
        session["pending_verify_email"] = user.email
        if otp_res.get("dev_preview_code"):
            session["dev_otp_hint"] = otp_res["dev_preview_code"]
            flash(
                f"SMTP is not configured locally. Dev verification OTP: {otp_res['dev_preview_code']}",
                "info",
            )
        elif otp_res.get("delivery", {}).get("sent"):
            session.pop("dev_otp_hint", None)
            flash(f"A 6-digit verification code has been sent to {user.email}.", "success")
        else:
            flash(
                "Account created, but email delivery failed or is unconfigured. Check SMTP settings or use resend.",
                "warning",
            )
        return redirect(url_for("auth.verify_email"))

    return render_template("auth/register.html")


@auth_bp.route("/verify-email", methods=["GET", "POST"])
def verify_email():
    email = (request.form.get("email") or session.get("pending_verify_email") or "").strip().lower()
    if request.method == "POST":
        code = (request.form.get("otp_code") or "").strip()
        res = verify_otp(email, code, purpose="register")
        if not res["ok"]:
            flash(res["error"], "danger")
            return render_template("auth/verify_otp.html", email=email, dev_otp=session.get("dev_otp_hint")), 400

        user = res["user"]
        session.pop("pending_verify_email", None)
        session.pop("dev_otp_hint", None)
        session.permanent = True
        login_user(user, remember=True)
        user.last_login_at = utcnow()
        db.session.add(
            ActivityLog(user_id=user.id, action="email_verified", module="auth", summary="Verified email via OTP.")
        )
        db.session.commit()
        flash("Email verified! Let's personalize your SmartLife OS experience.", "success")
        if not user.onboarding_completed:
            return redirect(url_for("main.onboarding"))
        return redirect(url_for("dashboard.index"))

    return render_template("auth/verify_otp.html", email=email, dev_otp=session.get("dev_otp_hint"))


@auth_bp.route("/resend-otp", methods=["POST"])
def resend_otp():
    email = (request.form.get("email") or session.get("pending_verify_email") or "").strip().lower()
    purpose = request.form.get("purpose", "register")
    user = User.query.filter_by(email=email).first()
    if not user:
        return jsonify({"ok": False, "message": "Account not found."}), 404

    res = issue_otp(user, purpose=purpose)
    if not res["ok"]:
        if request.is_json or request.headers.get("X-Requested-With") == "fetch":
            return jsonify(res), 429
        flash(res["message"], "warning")
        return redirect(url_for("auth.verify_email"))

    if res.get("dev_preview_code"):
        session["dev_otp_hint"] = res["dev_preview_code"]
        msg = f"SMTP unconfigured locally. Dev OTP: {res['dev_preview_code']}"
    else:
        msg = f"A fresh 6-digit OTP has been sent to {user.email}."

    if request.is_json or request.headers.get("X-Requested-With") == "fetch":
        return jsonify({"ok": True, "message": msg, "cooldown_seconds": res["cooldown_seconds"]})
    flash(msg, "success")
    return redirect(url_for("auth.verify_email"))


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    if request.method == "POST":
        if _is_rate_limited(f"login:{request.remote_addr}", max_hits=20, window_sec=300):
            flash("Too many login attempts. Please wait a few minutes.", "warning")
            return render_template("auth/login.html"), 429

        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        remember_me = request.form.get("remember", "on") in ("on", "true", "1", True)

        user = User.query.filter_by(email=email).first()
        if not user or not user.check_password(password):
            flash("Invalid email or password.", "danger")
            return render_template("auth/login.html"), 401

        if not user.is_verified:
            session["pending_verify_email"] = user.email
            issue_otp(user, purpose="register")
            flash("Please verify your email address before signing in. We sent a fresh OTP.", "warning")
            return redirect(url_for("auth.verify_email"))

        session.permanent = True
        login_user(user, remember=remember_me)
        user.last_login_at = utcnow()
        ensure_user_defaults(user)
        db.session.add(
            ActivityLog(user_id=user.id, action="login", module="auth", summary="Signed into SmartLife OS.")
        )
        db.session.commit()

        if not user.onboarding_completed:
            return redirect(url_for("main.onboarding"))
        next_url = request.args.get("next")
        if next_url and next_url.startswith("/"):
            return redirect(next_url)
        return redirect(url_for("dashboard.index"))

    return render_template("auth/login.html")


@auth_bp.route("/logout", methods=["POST", "GET"])
@login_required
def logout():
    logout_user()
    session.clear()
    flash("You have been signed out safely.", "info")
    return redirect(url_for("auth.login"))


@auth_bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        user = User.query.filter_by(email=email).first()
        if user:
            res = issue_otp(user, purpose="reset_password")
            session["reset_email"] = user.email
            if res.get("dev_preview_code"):
                flash(f"Dev reset OTP: {res['dev_preview_code']}", "info")
        flash("If an account exists for that email, a 6-digit password reset code has been sent.", "info")
        return redirect(url_for("auth.reset_password"))
    return render_template("auth/forgot_password.html")


@auth_bp.route("/reset-password", methods=["GET", "POST"])
def reset_password():
    email = (request.form.get("email") or session.get("reset_email") or "").strip().lower()
    if request.method == "POST":
        otp_code = (request.form.get("otp_code") or "").strip()
        new_pw = request.form.get("new_password") or ""
        confirm_pw = request.form.get("confirm_password") or ""

        if len(new_pw) < 8:
            flash("New password must be at least 8 characters.", "danger")
            return render_template("auth/reset_password.html", email=email), 400
        if new_pw != confirm_pw:
            flash("Passwords do not match.", "danger")
            return render_template("auth/reset_password.html", email=email), 400

        res = verify_otp(email, otp_code, purpose="reset_password")
        if not res["ok"]:
            flash(res["error"], "danger")
            return render_template("auth/reset_password.html", email=email), 400

        user = res["user"]
        user.set_password(new_pw)
        session.pop("reset_email", None)
        db.session.commit()
        flash("Password updated! You can now sign in with your new password.", "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/reset_password.html", email=email)
