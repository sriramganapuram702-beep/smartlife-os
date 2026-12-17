"""Smart Insights, Personal Analytics Reports (Daily/Weekly/Monthly/Yearly), and Time Audit."""
from __future__ import annotations

from flask import Blueprint, jsonify, render_template, request
from flask_login import current_user, login_required

from services.analytics_service import build_analytics_report
from services.date_utils import get_local_date_str

analytics_bp = Blueprint("analytics", __name__, url_prefix="/analytics")


@analytics_bp.route("/")
@login_required
def index():
    today_str = get_local_date_str(current_user)
    period = request.args.get("period", "weekly")
    if period not in ("daily", "weekly", "monthly", "yearly"):
        period = "weekly"
    report = build_analytics_report(current_user.id, today_str, period=period)
    return render_template("analytics.html", report=report, period=period, today_str=today_str)


@analytics_bp.route("/api/report")
@login_required
def api_report():
    today_str = get_local_date_str(current_user)
    period = request.args.get("period", "weekly")
    return jsonify(build_analytics_report(current_user.id, today_str, period=period))
