"""User data export (JSON, CSV) and Timetable ICS export."""
from __future__ import annotations

import csv
import io
from datetime import datetime, timezone

from models.academic import Assignment, Examination, StudySession, Subject
from models.growth import Goal, JournalEntry, Reminder
from models.planning import DailySubmission, MyDayActivity, Task, TimetableEntry
from models.user import User
from models.wellness import (
    EntertainmentLog,
    ExerciseLog,
    Habit,
    MealLog,
    SleepRecord,
    WaterLog,
)


def build_user_export_json(user: User) -> dict:
    """Serialize all private records owned by user into portable JSON structure."""
    return {
        "exported_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "profile": user.to_profile_dict(),
        "tasks": [
            {
                "id": t.id,
                "title": t.title,
                "category": t.category,
                "priority": t.priority,
                "due_date": t.due_date,
                "status": t.status,
                "estimated_minutes": t.estimated_minutes,
                "notes": t.notes,
            }
            for t in Task.query.filter_by(user_id=user.id).all()
        ],
        "my_day": [
            {
                "title": m.title,
                "date": m.activity_date,
                "time_of_day": m.time_of_day,
                "start_time": m.start_time,
                "end_time": m.end_time,
                "status": m.status,
            }
            for m in MyDayActivity.query.filter_by(user_id=user.id).all()
        ],
        "timetable": [
            {
                "title": tt.title,
                "date": tt.activity_date,
                "start_time": tt.start_time,
                "end_time": tt.end_time,
                "category": tt.category,
            }
            for tt in TimetableEntry.query.filter_by(user_id=user.id).all()
        ],
        "daily_history": [
            {
                "date": d.summary_date,
                "tasks_completed": d.tasks_completed,
                "calories": d.calories_total,
                "water_ml": d.water_ml,
                "exercise_minutes": d.exercise_minutes,
                "sleep_hours": d.sleep_hours,
            }
            for d in DailySubmission.query.filter_by(user_id=user.id).all()
        ],
        "meals": [
            {
                "date": m.log_date,
                "time": m.log_time,
                "category": m.meal_category,
                "food_name": m.food_name,
                "calories": m.calories,
                "protein_g": m.protein_g,
                "carbs_g": m.carbs_g,
                "fat_g": m.fat_g,
            }
            for m in MealLog.query.filter_by(user_id=user.id).all()
        ],
        "water_logs": [{"date": w.log_date, "amount_ml": w.amount_ml} for w in WaterLog.query.filter_by(user_id=user.id).all()],
        "exercise_logs": [
            {"date": e.log_date, "type": e.activity_type, "duration_minutes": e.duration_minutes, "distance_km": e.distance_km}
            for e in ExerciseLog.query.filter_by(user_id=user.id).all()
        ],
        "habits": [{"name": h.name, "frequency": h.frequency, "category": h.category} for h in Habit.query.filter_by(user_id=user.id).all()],
        "sleep_records": [
            {"date": sl.sleep_date, "actual_bedtime": sl.actual_bedtime, "actual_wakeup": sl.actual_wakeup, "duration_hours": sl.duration_hours}
            for sl in SleepRecord.query.filter_by(user_id=user.id).all()
        ],
        "entertainment_logs": [
            {"date": ent.log_date, "category": ent.category, "duration_minutes": ent.duration_minutes}
            for ent in EntertainmentLog.query.filter_by(user_id=user.id).all()
        ],
        "goals": [
            {"title": g.title, "type": g.goal_type, "target_date": g.target_date, "progress_pct": g.progress_pct, "status": g.status}
            for g in Goal.query.filter_by(user_id=user.id).all()
        ],
        "subjects": [{"name": s.name, "code": s.code} for s in Subject.query.filter_by(user_id=user.id).all()],
        "assignments": [{"title": a.title, "due_date": a.due_date, "status": a.status} for a in Assignment.query.filter_by(user_id=user.id).all()],
        "examinations": [{"title": ex.title, "exam_date": ex.exam_date} for ex in Examination.query.filter_by(user_id=user.id).all()],
        "study_sessions": [{"date": ss.session_date, "duration_minutes": ss.duration_minutes} for ss in StudySession.query.filter_by(user_id=user.id).all()],
        "reminders": [{"title": r.title, "date": r.remind_date, "time": r.remind_time} for r in Reminder.query.filter_by(user_id=user.id).all()],
        "journal_entries": [
            {"date": j.entry_date, "accomplishments": j.accomplishments, "learned": j.learned, "mood": j.mood}
            for j in JournalEntry.query.filter_by(user_id=user.id).all()
        ],
    }


def build_user_export_csv(user: User) -> str:
    """Export unified personal activity ledger in CSV format."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Module", "Date", "Title/Item", "Category", "Metric/Value", "Status/Notes"])

    for t in Task.query.filter_by(user_id=user.id).all():
        writer.writerow(["Task", t.due_date or "", t.title, t.category, f"{t.estimated_minutes}m", t.status])
    for m in MealLog.query.filter_by(user_id=user.id).all():
        writer.writerow(["Meal", m.log_date, m.food_name, m.meal_category, f"{m.calories or 0} kcal", m.notes])
    for e in ExerciseLog.query.filter_by(user_id=user.id).all():
        writer.writerow(["Exercise", e.log_date, e.activity_type, "Fitness", f"{e.duration_minutes}m", e.notes])
    for sl in SleepRecord.query.filter_by(user_id=user.id).all():
        writer.writerow(["Sleep", sl.sleep_date, f"{sl.actual_bedtime}-{sl.actual_wakeup}", "Sleep", f"{sl.duration_hours}h", sl.notes])
    for g in Goal.query.filter_by(user_id=user.id).all():
        writer.writerow(["Goal", g.target_date, g.title, g.goal_type, f"{g.progress_pct}%", g.status])

    return buf.getvalue()


def build_timetable_ics(user: User) -> str:
    """Generate RFC 5545 iCalendar (.ics) file from user's timetable entries."""
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//SmartLife OS//Timetable//EN",
        f"X-WR-CALNAME:{user.full_name} SmartLife OS",
    ]
    for tt in TimetableEntry.query.filter_by(user_id=user.id).order_by(TimetableEntry.activity_date).all():
        d_clean = tt.activity_date.replace("-", "")
        s_clean = tt.start_time.replace(":", "") + "00"
        e_clean = tt.end_time.replace(":", "") + "00"
        lines.extend(
            [
                "BEGIN:VEVENT",
                f"UID:smartlife-{tt.id}@smartlife.os",
                f"DTSTART:{d_clean}T{s_clean}",
                f"DTEND:{d_clean}T{e_clean}",
                f"SUMMARY:{tt.title}",
                f"DESCRIPTION:{(tt.description or '').replace(chr(10), ' ')}",
                f"CATEGORIES:{tt.category}",
                "END:VEVENT",
            ]
        )
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines)
