"""Wellness routes: Meals & Nutrition, Water, Exercise, Habits, Sleep, Digital Wellbeing."""
from __future__ import annotations

from datetime import datetime, timedelta

from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from database import db
from models.wellness import (
    EntertainmentLog,
    ExerciseLog,
    Habit,
    HabitLog,
    MealLog,
    SleepRecord,
    WaterLog,
)
from services.date_utils import get_local_date_str
from services.notification_service import compute_habit_streak, create_notification, evaluate_achievements

wellness_bp = Blueprint("wellness", __name__)


# ---------------- MEALS, NUTRITION & WATER ----------------

@wellness_bp.route("/meals")
@login_required
def meals():
    selected_date = get_local_date_str(current_user)
    meal_rows = (
        MealLog.query.filter_by(user_id=current_user.id, log_date=selected_date)
        .order_by(MealLog.log_time.asc())
        .all()
    )
    water_rows = WaterLog.query.filter_by(user_id=current_user.id, log_date=selected_date).all()
    water_total = sum(w.amount_ml for w in water_rows)

    totals = {
        "calories": round(sum(float(m.calories or 0) for m in meal_rows), 1),
        "protein": round(sum(float(m.protein_g or 0) for m in meal_rows), 1),
        "carbs": round(sum(float(m.carbs_g or 0) for m in meal_rows), 1),
        "fat": round(sum(float(m.fat_g or 0) for m in meal_rows), 1),
        "fruits": round(sum(float(m.fruits_servings or 0) for m in meal_rows), 1),
        "veggies": round(sum(float(m.veggies_servings or 0) for m in meal_rows), 1),
    }

    recent_history = (
        MealLog.query.filter_by(user_id=current_user.id)
        .order_by(MealLog.log_date.desc(), MealLog.log_time.desc())
        .limit(30)
        .all()
    )
    return render_template(
        "meals.html",
        selected_date=selected_date,
        meal_rows=meal_rows,
        water_rows=water_rows,
        water_total=water_total,
        totals=totals,
        recent_history=recent_history,
    )


@wellness_bp.route("/meals/add", methods=["POST"])
@login_required
def add_meal():
    log_date = get_local_date_str(current_user, request.form.get("log_date"))
    food_name = (request.form.get("food_name") or "").strip()
    if not food_name:
        flash("Please enter a food name.", "danger")
        return redirect(url_for("wellness.meals", date=log_date))

    entry = MealLog(
        user_id=current_user.id,
        log_date=log_date,
        log_time=request.form.get("log_time") or "09:00",
        meal_category=request.form.get("meal_category", "breakfast"),
        food_name=food_name,
        calories=request.form.get("calories", type=float),
        protein_g=request.form.get("protein_g", type=float),
        carbs_g=request.form.get("carbs_g", type=float),
        fat_g=request.form.get("fat_g", type=float),
        fruits_servings=float(request.form.get("fruits_servings", 0) or 0),
        veggies_servings=float(request.form.get("veggies_servings", 0) or 0),
        notes=request.form.get("notes", ""),
    )
    db.session.add(entry)
    db.session.commit()
    flash(f"Logged {food_name}.", "success")
    return redirect(url_for("wellness.meals", date=log_date))


@wellness_bp.route("/meals/<int:meal_id>/delete", methods=["POST"])
@login_required
def delete_meal(meal_id: int):
    m = MealLog.query.filter_by(id=meal_id, user_id=current_user.id).first_or_404()
    d = m.log_date
    db.session.delete(m)
    db.session.commit()
    flash("Meal entry removed.", "info")
    return redirect(url_for("wellness.meals", date=d))


@wellness_bp.route("/water/add", methods=["POST"])
@login_required
def add_water():
    """Add water intake cleanly without ever modifying or clearing meal logs."""
    data = request.get_json(silent=True) or request.form
    log_date = get_local_date_str(current_user, data.get("log_date"))
    amount_ml = max(50, min(5000, int(data.get("amount_ml", 250) or 250)))
    db.session.add(WaterLog(user_id=current_user.id, log_date=log_date, amount_ml=amount_ml, note=data.get("note", "")))
    db.session.commit()
    total_ml = sum(w.amount_ml for w in WaterLog.query.filter_by(user_id=current_user.id, log_date=log_date).all())
    if request.is_json:
        return jsonify({"ok": True, "water_total_ml": total_ml, "log_date": log_date})
    flash(f"Added {amount_ml} ml water.", "success")
    return redirect(url_for("wellness.meals", date=log_date))


# ---------------- EXERCISE & PHYSICAL ACTIVITY ----------------

@wellness_bp.route("/exercise")
@login_required
def exercise():
    selected_date = get_local_date_str(current_user)
    ref = datetime.strptime(selected_date, "%Y-%m-%d").date()
    week_start = (ref - timedelta(days=6)).isoformat()
    month_start = ref.replace(day=1).isoformat()

    all_logs = ExerciseLog.query.filter_by(user_id=current_user.id).order_by(ExerciseLog.log_date.desc()).all()
    today_mins = sum(e.duration_minutes for e in all_logs if e.log_date == selected_date)
    week_mins = sum(e.duration_minutes for e in all_logs if week_start <= e.log_date <= selected_date)
    month_mins = sum(e.duration_minutes for e in all_logs if month_start <= e.log_date <= selected_date)
    total_mins = sum(e.duration_minutes for e in all_logs)
    return render_template(
        "exercise.html",
        selected_date=selected_date,
        logs=all_logs[:30],
        today_mins=today_mins,
        week_mins=week_mins,
        month_mins=month_mins,
        total_mins=total_mins,
    )


@wellness_bp.route("/exercise/add", methods=["POST"])
@login_required
def add_exercise():
    log_date = get_local_date_str(current_user, request.form.get("log_date"))
    atype = (request.form.get("activity_type") or "Walking").strip()
    dur = max(1, int(request.form.get("duration_minutes", 30) or 30))
    dist = request.form.get("distance_km", type=float)
    db.session.add(
        ExerciseLog(
            user_id=current_user.id,
            log_date=log_date,
            activity_type=atype,
            duration_minutes=dur,
            distance_km=dist,
            notes=request.form.get("notes", ""),
        )
    )
    db.session.commit()
    flash(f"Recorded {dur} min of {atype}.", "success")
    return redirect(url_for("wellness.exercise", date=log_date))


@wellness_bp.route("/exercise/<int:ex_id>/delete", methods=["POST"])
@login_required
def delete_exercise(ex_id: int):
    ex = ExerciseLog.query.filter_by(id=ex_id, user_id=current_user.id).first_or_404()
    db.session.delete(ex)
    db.session.commit()
    flash("Exercise record deleted.", "info")
    return redirect(url_for("wellness.exercise"))


# ---------------- HABITS ----------------

@wellness_bp.route("/habits")
@login_required
def habits():
    today_str = get_local_date_str(current_user)
    user_habits = Habit.query.filter_by(user_id=current_user.id, is_active=True).all()
    habit_views = []
    for h in user_habits:
        logs = HabitLog.query.filter_by(habit_id=h.id, completed=True).all()
        done_dates = {l.log_date for l in logs}
        streak = compute_habit_streak(h.id, today_str)
        ref = datetime.strptime(today_str, "%Y-%m-%d").date()
        recent_days = []
        for offset in range(13, -1, -1):
            d_str = (ref - timedelta(days=offset)).isoformat()
            recent_days.append({"date": d_str, "done": d_str in done_dates})
        habit_views.append(
            {
                "habit": h,
                "done_today": today_str in done_dates,
                "streak": streak,
                "total_done": len(done_dates),
                "recent_days": recent_days,
            }
        )
    return render_template("habits.html", today_str=today_str, habit_views=habit_views)


@wellness_bp.route("/habits/create", methods=["POST"])
@login_required
def create_habit():
    name = (request.form.get("name") or "").strip()
    if not name:
        flash("Habit name is required.", "danger")
        return redirect(url_for("wellness.habits"))
    db.session.add(
        Habit(
            user_id=current_user.id,
            name=name,
            category=request.form.get("category", "Routine"),
            frequency=request.form.get("frequency", "daily"),
            target_count=max(1, int(request.form.get("target_count", 1) or 1)),
            schedule_days=request.form.get("schedule_days", "Mon,Tue,Wed,Thu,Fri,Sat,Sun"),
            color=request.form.get("color", "#10b981"),
        )
    )
    db.session.commit()
    flash(f"Habit '{name}' created.", "success")
    return redirect(url_for("wellness.habits"))


@wellness_bp.route("/habits/<int:habit_id>/toggle", methods=["POST"])
@login_required
def toggle_habit(habit_id: int):
    habit = Habit.query.filter_by(id=habit_id, user_id=current_user.id).first_or_404()
    log_date = get_local_date_str(current_user, request.form.get("log_date"))
    existing = HabitLog.query.filter_by(habit_id=habit.id, log_date=log_date).first()
    if existing:
        existing.completed = not existing.completed
    else:
        db.session.add(HabitLog(habit_id=habit.id, user_id=current_user.id, log_date=log_date, completed=True))
    db.session.commit()
    evaluate_achievements(current_user.id, log_date)
    return redirect(url_for("wellness.habits", date=log_date))


@wellness_bp.route("/habits/<int:habit_id>/delete", methods=["POST"])
@login_required
def delete_habit(habit_id: int):
    habit = Habit.query.filter_by(id=habit_id, user_id=current_user.id).first_or_404()
    db.session.delete(habit)
    db.session.commit()
    flash("Habit removed.", "info")
    return redirect(url_for("wellness.habits"))


# ---------------- SLEEP MANAGEMENT ----------------

def _calc_sleep_hours(bedtime: str, wakeup: str) -> float:
    try:
        bh, bm = map(int, bedtime.split(":"))
        wh, wm = map(int, wakeup.split(":"))
        b_mins = bh * 60 + bm
        w_mins = wh * 60 + wm
        if w_mins <= b_mins:
            w_mins += 24 * 60
        return round((w_mins - b_mins) / 60.0, 2)
    except Exception:
        return 8.0


@wellness_bp.route("/sleep", methods=["GET", "POST"])
@login_required
def sleep():
    today_str = get_local_date_str(current_user)
    if request.method == "POST":
        s_date = get_local_date_str(current_user, request.form.get("sleep_date"))
        a_bed = request.form.get("actual_bedtime", "23:00")
        a_wake = request.form.get("actual_wakeup", "07:00")
        dur = request.form.get("duration_hours", type=float)
        if not dur or dur <= 0:
            dur = _calc_sleep_hours(a_bed, a_wake)
        db.session.add(
            SleepRecord(
                user_id=current_user.id,
                sleep_date=s_date,
                planned_bedtime=request.form.get("planned_bedtime", "22:30"),
                planned_wakeup=request.form.get("planned_wakeup", "06:30"),
                actual_bedtime=a_bed,
                actual_wakeup=a_wake,
                duration_hours=dur,
                notes=request.form.get("notes", ""),
            )
        )
        db.session.commit()
        flash("Sleep record saved.", "success")
        return redirect(url_for("wellness.sleep"))

    records = SleepRecord.query.filter_by(user_id=current_user.id).order_by(SleepRecord.sleep_date.desc()).limit(21).all()
    avg_hours = round(sum(r.duration_hours for r in records) / len(records), 2) if records else 0.0
    return render_template("sleep.html", today_str=today_str, records=records, avg_hours=avg_hours)


# ---------------- DIGITAL WELLBEING & ENTERTAINMENT ----------------

@wellness_bp.route("/wellbeing", methods=["GET", "POST"])
@login_required
def wellbeing():
    today_str = get_local_date_str(current_user)
    if request.method == "POST":
        log_date = get_local_date_str(current_user, request.form.get("log_date"))
        cat = request.form.get("category", "youtube")
        dur = max(1, int(request.form.get("duration_minutes", 30) or 30))
        limit_mins = max(10, int(request.form.get("daily_limit_minutes", 90) or 90))
        db.session.add(
            EntertainmentLog(
                user_id=current_user.id,
                log_date=log_date,
                category=cat,
                title=request.form.get("title", ""),
                duration_minutes=dur,
                daily_limit_minutes=limit_mins,
                notes=request.form.get("notes", ""),
            )
        )
        db.session.commit()

        today_cat_total = sum(
            e.duration_minutes
            for e in EntertainmentLog.query.filter_by(user_id=current_user.id, log_date=log_date, category=cat).all()
        )
        if today_cat_total > limit_mins:
            create_notification(
                current_user.id,
                title=f"Digital Wellbeing Notice: {cat.replace('_', ' ').title()}",
                message=f"You have logged {today_cat_total} min today, exceeding your {limit_mins} min personal limit.",
                category="wellbeing",
                link_url="/wellbeing",
            )
            flash(
                f"Logged {dur} min. Note: total for {cat} today ({today_cat_total} min) is above your {limit_mins} min limit.",
                "warning",
            )
        else:
            flash("Entertainment entry logged.", "success")
        return redirect(url_for("wellness.wellbeing"))

    logs = EntertainmentLog.query.filter_by(user_id=current_user.id).order_by(EntertainmentLog.log_date.desc()).limit(30).all()
    today_total = sum(e.duration_minutes for e in logs if e.log_date == today_str)
    return render_template("wellbeing.html", today_str=today_str, logs=logs, today_total=today_total)
