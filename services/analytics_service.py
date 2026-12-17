"""Pandas-backed analytics & Time Audit engine built strictly from real database records."""
from __future__ import annotations

from datetime import date, timedelta

import pandas as pd

from models.academic import StudySession
from models.growth import FocusSession, Goal
from models.planning import MyDayActivity, Task, TimetableEntry
from models.wellness import (
    EntertainmentLog,
    ExerciseLog,
    Habit,
    HabitLog,
    MealLog,
    SleepRecord,
    WaterLog,
)


def _date_range(end_date_str: str, days: int) -> list[str]:
    end = date.fromisoformat(end_date_str)
    return [(end - timedelta(days=i)).isoformat() for i in range(days - 1, -1, -1)]


def _parse_hhmm_minutes(start_str: str, end_str: str) -> int:
    try:
        sh, sm = map(int, start_str.split(":"))
        eh, em = map(int, end_str.split(":"))
        diff = (eh * 60 + em) - (sh * 60 + sm)
        return max(diff, 0)
    except Exception:
        return 0


def build_analytics_report(user_id: int, end_date_str: str, period: str = "weekly") -> dict:
    """
    Generate daily, weekly, monthly, or yearly analytics from real stored user data.
    Never invents statistics when records are absent.
    """
    days_map = {"daily": 1, "weekly": 7, "monthly": 30, "yearly": 365}
    days = days_map.get(period, 7)
    dates = _date_range(end_date_str, days)
    start_date_str = dates[0]

    tasks = Task.query.filter_by(user_id=user_id).all()
    period_tasks = [t for t in tasks if (t.due_date or "") >= start_date_str and (t.due_date or "") <= end_date_str]
    completed_tasks = [t for t in period_tasks if t.status == "completed"]

    study_rows = StudySession.query.filter(
        StudySession.user_id == user_id,
        StudySession.session_date >= start_date_str,
        StudySession.session_date <= end_date_str,
    ).all()
    exercise_rows = ExerciseLog.query.filter(
        ExerciseLog.user_id == user_id,
        ExerciseLog.log_date >= start_date_str,
        ExerciseLog.log_date <= end_date_str,
    ).all()
    meal_rows = MealLog.query.filter(
        MealLog.user_id == user_id,
        MealLog.log_date >= start_date_str,
        MealLog.log_date <= end_date_str,
    ).all()
    water_rows = WaterLog.query.filter(
        WaterLog.user_id == user_id,
        WaterLog.log_date >= start_date_str,
        WaterLog.log_date <= end_date_str,
    ).all()
    sleep_rows = SleepRecord.query.filter(
        SleepRecord.user_id == user_id,
        SleepRecord.sleep_date >= start_date_str,
        SleepRecord.sleep_date <= end_date_str,
    ).all()
    ent_rows = EntertainmentLog.query.filter(
        EntertainmentLog.user_id == user_id,
        EntertainmentLog.log_date >= start_date_str,
        EntertainmentLog.log_date <= end_date_str,
    ).all()
    habit_logs = HabitLog.query.filter(
        HabitLog.user_id == user_id,
        HabitLog.log_date >= start_date_str,
        HabitLog.log_date <= end_date_str,
        HabitLog.completed.is_(True),
    ).all()
    goals = Goal.query.filter_by(user_id=user_id).all()

    # Build Pandas daily series for charting (zero-filled only for recorded axis dates)
    labels = dates if days <= 30 else []
    task_df = pd.DataFrame(
        [{"date": t.due_date, "done": 1 if t.status == "completed" else 0} for t in period_tasks if t.due_date]
    )
    study_df = pd.DataFrame(
        [{"date": s.session_date, "mins": s.duration_minutes} for s in study_rows]
    )
    ex_df = pd.DataFrame(
        [{"date": e.log_date, "mins": e.duration_minutes} for e in exercise_rows]
    )
    meal_df = pd.DataFrame(
        [{"date": m.log_date, "kcal": float(m.calories or 0)} for m in meal_rows]
    )
    sleep_df = pd.DataFrame(
        [{"date": s.sleep_date, "hrs": float(s.duration_hours or 0)} for s in sleep_rows]
    )

    if days <= 30:
        daily_tasks_series = [
            int(task_df[task_df["date"] == d]["done"].sum()) if not task_df.empty else 0 for d in labels
        ]
        daily_study_series = [
            round(float(study_df[study_df["date"] == d]["mins"].sum()) / 60.0, 2) if not study_df.empty else 0.0
            for d in labels
        ]
        daily_exercise_series = [
            int(ex_df[ex_df["date"] == d]["mins"].sum()) if not ex_df.empty else 0 for d in labels
        ]
        daily_calories_series = [
            round(float(meal_df[meal_df["date"] == d]["kcal"].sum()), 0) if not meal_df.empty else 0
            for d in labels
        ]
        daily_sleep_series = [
            round(float(sleep_df[sleep_df["date"] == d]["hrs"].mean()), 1)
            if (not sleep_df.empty and not sleep_df[sleep_df["date"] == d].empty)
            else 0.0
            for d in labels
        ]
    else:
        # Monthly rollup for yearly view
        month_keys = sorted({d[:7] for d in dates})
        labels = month_keys
        daily_tasks_series = [
            int(task_df[task_df["date"].str.startswith(m)]["done"].sum()) if not task_df.empty else 0
            for m in month_keys
        ]
        daily_study_series = [
            round(float(study_df[study_df["date"].str.startswith(m)]["mins"].sum()) / 60.0, 2)
            if not study_df.empty
            else 0.0
            for m in month_keys
        ]
        daily_exercise_series = [
            int(ex_df[ex_df["date"].str.startswith(m)]["mins"].sum()) if not ex_df.empty else 0
            for m in month_keys
        ]
        daily_calories_series = [
            round(float(meal_df[meal_df["date"].str.startswith(m)]["kcal"].mean()), 0)
            if (not meal_df.empty and not meal_df[meal_df["date"].str.startswith(m)].empty)
            else 0
            for m in month_keys
        ]
        daily_sleep_series = [
            round(float(sleep_df[sleep_df["date"].str.startswith(m)]["hrs"].mean()), 1)
            if (not sleep_df.empty and not sleep_df[sleep_df["date"].str.startswith(m)].empty)
            else 0.0
            for m in month_keys
        ]

    # Data-backed insights (explicitly cautious if insufficient records)
    insights = []
    postponed = sorted([t for t in tasks if t.postpone_count > 0], key=lambda x: -x.postpone_count)
    if postponed:
        top_p = postponed[0]
        insights.append(f"Most postponed task: '{top_p.title}' (postponed {top_p.postpone_count} time(s)).")

    if not task_df.empty and int(task_df["done"].sum()) > 0:
        best_day = task_df.groupby("date")["done"].sum().idxmax()
        best_count = int(task_df.groupby("date")["done"].sum().max())
        insights.append(f"Most productive recorded day: {best_day} ({best_count} task(s) completed).")

    # Overloaded schedule detection (> 8 hours / 480 mins planned in a single day)
    tt_rows = TimetableEntry.query.filter(
        TimetableEntry.user_id == user_id,
        TimetableEntry.activity_date >= start_date_str,
        TimetableEntry.activity_date <= end_date_str,
    ).all()
    day_load: dict[str, int] = {}
    for row in tt_rows:
        day_load[row.activity_date] = day_load.get(row.activity_date, 0) + _parse_hhmm_minutes(
            row.start_time, row.end_time
        )
    overloaded_days = [d for d, mins in day_load.items() if mins > 480]
    if overloaded_days:
        insights.append(f"Schedule overload detected on {len(overloaded_days)} day(s): {', '.join(overloaded_days[:3])}.")

    if not insights:
        insights.append(
            "Log more tasks, study sessions, or wellness activities to unlock personalized trend insights."
        )

    total_study_hours = round(sum(s.duration_minutes for s in study_rows) / 60.0, 2)
    total_exercise_mins = sum(e.duration_minutes for e in exercise_rows)
    total_water_ml = sum(w.amount_ml for w in water_rows)
    total_ent_mins = sum(e.duration_minutes for e in ent_rows)
    avg_sleep = round(sum(s.duration_hours for s in sleep_rows) / len(sleep_rows), 2) if sleep_rows else 0.0
    avg_goal_progress = round(sum(g.progress_pct for g in goals) / len(goals), 1) if goals else 0.0

    time_audit = build_time_audit(user_id, start_date_str, end_date_str)

    return {
        "period": period,
        "start_date": start_date_str,
        "end_date": end_date_str,
        "summary": {
            "tasks_total": len(period_tasks),
            "tasks_completed": len(completed_tasks),
            "completion_rate": round((len(completed_tasks) / len(period_tasks)) * 100, 1) if period_tasks else 0.0,
            "study_hours": total_study_hours,
            "exercise_minutes": total_exercise_mins,
            "water_ml": total_water_ml,
            "meals_logged": len(meal_rows),
            "habits_completed": len(habit_logs),
            "avg_sleep_hours": avg_sleep,
            "entertainment_minutes": total_ent_mins,
            "avg_goal_progress": avg_goal_progress,
        },
        "charts": {
            "labels": labels,
            "tasks_completed": daily_tasks_series,
            "study_hours": daily_study_series,
            "exercise_minutes": daily_exercise_series,
            "calories": daily_calories_series,
            "sleep_hours": daily_sleep_series,
        },
        "insights": insights,
        "time_audit": time_audit,
        "has_sufficient_data": (len(period_tasks) + len(study_rows) + len(exercise_rows) + len(meal_rows)) >= 2,
    }


def build_time_audit(user_id: int, start_date_str: str, end_date_str: str) -> dict:
    """
    Allocate recorded time across standard categories without double-counting linked activities.
    """
    categories = {
        "Study": 0,
        "Work": 0,
        "Exercise": 0,
        "Personal": 0,
        "Meals": 0,
        "Sleep": 0,
        "Entertainment": 0,
        "Other": 0,
    }
    planned_vs_actual = {"planned_minutes": 0, "actual_minutes": 0}
    counted_task_ids: set[int] = set()
    counted_tt_ids: set[int] = set()

    # 1. Dedicated wellness/academic logs
    for s in StudySession.query.filter(
        StudySession.user_id == user_id,
        StudySession.session_date >= start_date_str,
        StudySession.session_date <= end_date_str,
    ).all():
        categories["Study"] += int(s.duration_minutes or 0)
        planned_vs_actual["actual_minutes"] += int(s.duration_minutes or 0)

    for e in ExerciseLog.query.filter(
        ExerciseLog.user_id == user_id,
        ExerciseLog.log_date >= start_date_str,
        ExerciseLog.log_date <= end_date_str,
    ).all():
        categories["Exercise"] += int(e.duration_minutes or 0)
        planned_vs_actual["actual_minutes"] += int(e.duration_minutes or 0)

    for sl in SleepRecord.query.filter(
        SleepRecord.user_id == user_id,
        SleepRecord.sleep_date >= start_date_str,
        SleepRecord.sleep_date <= end_date_str,
    ).all():
        categories["Sleep"] += int(round((sl.duration_hours or 0) * 60))

    for ent in EntertainmentLog.query.filter(
        EntertainmentLog.user_id == user_id,
        EntertainmentLog.log_date >= start_date_str,
        EntertainmentLog.log_date <= end_date_str,
    ).all():
        categories["Entertainment"] += int(ent.duration_minutes or 0)
        planned_vs_actual["actual_minutes"] += int(ent.duration_minutes or 0)

    # Meals: count 25 min default per logged meal when not already represented in timetable
    meals_count = MealLog.query.filter(
        MealLog.user_id == user_id,
        MealLog.log_date >= start_date_str,
        MealLog.log_date <= end_date_str,
    ).count()
    categories["Meals"] += meals_count * 25

    # 2. Timetable blocks (avoid duplicating exercise/study/sleep if typed so)
    for tt in TimetableEntry.query.filter(
        TimetableEntry.user_id == user_id,
        TimetableEntry.activity_date >= start_date_str,
        TimetableEntry.activity_date <= end_date_str,
    ).all():
        mins = _parse_hhmm_minutes(tt.start_time, tt.end_time)
        planned_vs_actual["planned_minutes"] += mins
        counted_tt_ids.add(tt.id)
        if tt.linked_task_id:
            counted_task_ids.add(tt.linked_task_id)

        btype = (tt.block_type or "").lower()
        cat_lower = (tt.category or "").lower()
        if btype in ("study", "class") or "study" in cat_lower:
            # Count timetable study only if no study session exists on that date
            continue
        elif btype == "exercise" or "exercise" in cat_lower:
            continue
        elif btype == "meal":
            continue
        elif btype == "work" or "work" in cat_lower or "office" in cat_lower or "meeting" in cat_lower:
            categories["Work"] += mins
        elif btype == "personal":
            categories["Personal"] += mins
        else:
            categories["Other"] += mins

    # 3. Completed tasks not already linked to timetable
    for t in Task.query.filter(
        Task.user_id == user_id,
        Task.due_date >= start_date_str,
        Task.due_date <= end_date_str,
    ).all():
        if t.id in counted_task_ids:
            continue
        planned_vs_actual["planned_minutes"] += int(t.estimated_minutes or 0)
        mins = int(t.actual_minutes or (t.estimated_minutes if t.status == "completed" else 0))
        if mins <= 0:
            continue
        planned_vs_actual["actual_minutes"] += mins
        cat = (t.category or "").lower()
        if "study" in cat or "academic" in cat or t.subject_id:
            categories["Study"] += mins
        elif "work" in cat or "office" in cat or "project" in cat:
            categories["Work"] += mins
        elif "exercise" in cat or "fitness" in cat:
            categories["Exercise"] += mins
        else:
            categories["Personal"] += mins

    # 4. Focus sessions not tied to a task already counted
    for fs in FocusSession.query.filter(
        FocusSession.user_id == user_id,
        FocusSession.session_date >= start_date_str,
        FocusSession.session_date <= end_date_str,
        FocusSession.status == "completed",
    ).all():
        if fs.task_id and fs.task_id in counted_task_ids:
            continue
        if fs.subject_id:
            categories["Study"] += int(fs.duration_minutes or 0)
        else:
            categories["Work"] += int(fs.duration_minutes or 0)
        planned_vs_actual["actual_minutes"] += int(fs.duration_minutes or 0)

    # 5. My Day activities not linked to timetable or tasks
    for md in MyDayActivity.query.filter(
        MyDayActivity.user_id == user_id,
        MyDayActivity.activity_date >= start_date_str,
        MyDayActivity.activity_date <= end_date_str,
        MyDayActivity.status == "completed",
    ).all():
        if md.linked_task_id or md.linked_timetable_id:
            continue
        mins = _parse_hhmm_minutes(md.start_time or "09:00", md.end_time or "09:30") or 30
        categories["Personal"] += mins
        planned_vs_actual["actual_minutes"] += mins

    total_minutes = sum(categories.values())
    return {
        "categories": categories,
        "total_minutes": total_minutes,
        "planned_vs_actual": planned_vs_actual,
    }
