"""Goals, Milestones, Gamification Achievements, and Shareable Streak Cards."""
from __future__ import annotations

from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from database import db
from models.growth import Achievement, Goal, GoalMilestone, UserAchievement
from models.user import utcnow
from services.date_utils import get_local_date_str
from services.notification_service import compute_max_user_streak, evaluate_achievements

goals_bp = Blueprint("goals", __name__)


@goals_bp.route("/goals")
@login_required
def index():
    today_str = get_local_date_str(current_user)
    goals = Goal.query.filter_by(user_id=current_user.id).order_by(Goal.target_date.asc()).all()
    return render_template("goals.html", today_str=today_str, goals=goals)


@goals_bp.route("/goals/create", methods=["POST"])
@login_required
def create_goal():
    title = (request.form.get("title") or "").strip()
    if not title:
        flash("Goal name is required.", "danger")
        return redirect(url_for("goals.index"))
    today_str = get_local_date_str(current_user)
    goal = Goal(
        user_id=current_user.id,
        title=title,
        description=request.form.get("description", ""),
        goal_type=request.form.get("goal_type", "monthly"),
        category=request.form.get("category", "Personal Development"),
        start_date=request.form.get("start_date") or today_str,
        target_date=request.form.get("target_date") or today_str,
    )
    db.session.add(goal)
    db.session.commit()
    flash("Goal created.", "success")
    return redirect(url_for("goals.index"))


@goals_bp.route("/goals/<int:goal_id>/milestone", methods=["POST"])
@login_required
def add_milestone(goal_id: int):
    goal = Goal.query.filter_by(id=goal_id, user_id=current_user.id).first_or_404()
    title = (request.form.get("title") or "").strip()
    if title:
        db.session.add(
            GoalMilestone(
                goal_id=goal.id,
                user_id=current_user.id,
                title=title,
                due_date=request.form.get("due_date") or goal.target_date,
            )
        )
        db.session.commit()
        _recalc_goal_progress(goal)
    return redirect(url_for("goals.index"))


def _recalc_goal_progress(goal: Goal) -> None:
    milestones = GoalMilestone.query.filter_by(goal_id=goal.id).all()
    if milestones:
        done = sum(1 for m in milestones if m.is_completed)
        goal.progress_pct = round((done / len(milestones)) * 100)
        if goal.progress_pct == 100:
            goal.status = "completed"
        elif goal.status == "completed":
            goal.status = "active"
    db.session.commit()


@goals_bp.route("/goals/milestones/<int:mid>/toggle", methods=["POST"])
@login_required
def toggle_milestone(mid: int):
    ms = GoalMilestone.query.filter_by(id=mid, user_id=current_user.id).first_or_404()
    ms.is_completed = not ms.is_completed
    ms.completed_at = utcnow() if ms.is_completed else None
    db.session.commit()
    goal = Goal.query.filter_by(id=ms.goal_id, user_id=current_user.id).first()
    if goal:
        _recalc_goal_progress(goal)
    evaluate_achievements(current_user.id, get_local_date_str(current_user))
    return redirect(url_for("goals.index"))


@goals_bp.route("/goals/<int:goal_id>/complete", methods=["POST"])
@login_required
def complete_goal(goal_id: int):
    goal = Goal.query.filter_by(id=goal_id, user_id=current_user.id).first_or_404()
    goal.progress_pct = 100
    goal.status = "completed"
    db.session.commit()
    evaluate_achievements(current_user.id, get_local_date_str(current_user))
    flash(f"Congratulations! Goal '{goal.title}' marked complete.", "success")
    return redirect(url_for("goals.index"))


@goals_bp.route("/goals/<int:goal_id>/delete", methods=["POST"])
@login_required
def delete_goal(goal_id: int):
    goal = Goal.query.filter_by(id=goal_id, user_id=current_user.id).first_or_404()
    db.session.delete(goal)
    db.session.commit()
    flash("Goal deleted.", "info")
    return redirect(url_for("goals.index"))


@goals_bp.route("/achievements")
@login_required
def achievements():
    today_str = get_local_date_str(current_user)
    evaluate_achievements(current_user.id, today_str)
    all_badges = Achievement.query.all()
    unlocked = {ua.achievement_id: ua.unlocked_at for ua in UserAchievement.query.filter_by(user_id=current_user.id).all()}
    max_streak = compute_max_user_streak(current_user.id, today_str)
    return render_template(
        "achievements.html",
        all_badges=all_badges,
        unlocked=unlocked,
        max_streak=max_streak,
        today_str=today_str,
    )
