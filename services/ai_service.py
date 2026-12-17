"""Modular AI Life Assistant: Rule-based Scheduling Engine + Optional LLM Enhancement."""
from __future__ import annotations

import logging
from datetime import date, datetime, timedelta

from flask import current_app

from models.academic import Assignment, Examination, StudySession, Subject
from models.growth import Goal
from models.planning import Task, TimetableEntry
from models.user import User
from models.wellness import ExerciseLog, MealLog, WaterLog

logger = logging.getLogger(__name__)


def _to_mins(hhmm: str) -> int:
    h, m = map(int, hhmm.split(":"))
    return h * 60 + m


def _to_hhmm(mins: int) -> str:
    h = mins // 60
    m = mins % 60
    return f"{h:02d}:{m:02d}"


def find_free_slots(user_id: int, target_date: str, day_start: str = "07:00", day_end: str = "22:00") -> list[dict]:
    """Identify genuinely open time slots on target_date respecting fixed timetable blocks."""
    entries = TimetableEntry.query.filter_by(user_id=user_id, activity_date=target_date).all()
    busy = []
    for e in entries:
        try:
            s = _to_mins(e.start_time)
            end = _to_mins(e.end_time)
            if end > s:
                busy.append((s, end))
        except Exception:
            continue

    busy.sort()
    merged: list[list[int]] = []
    for s, e in busy:
        if not merged or s > merged[-1][1]:
            merged.append([s, e])
        else:
            merged[-1][1] = max(merged[-1][1], e)

    start_cursor = _to_mins(day_start)
    end_limit = _to_mins(day_end)
    free_slots: list[dict] = []

    for b_start, b_end in merged:
        if b_start > start_cursor:
            gap = b_start - start_cursor
            if gap >= 20:
                free_slots.append(
                    {
                        "start_time": _to_hhmm(start_cursor),
                        "end_time": _to_hhmm(b_start),
                        "duration_minutes": gap,
                    }
                )
        start_cursor = max(start_cursor, b_end)

    if start_cursor < end_limit and (end_limit - start_cursor) >= 20:
        free_slots.append(
            {
                "start_time": _to_hhmm(start_cursor),
                "end_time": _to_hhmm(end_limit),
                "duration_minutes": end_limit - start_cursor,
            }
        )
    return free_slots


def generate_schedule_suggestions(user: User, target_date: str) -> dict:
    """
    Deterministic rule-based daily schedule generator.
    Respects fixed timetable commitments, avoids overlaps, inserts breaks,
    and prioritizes tasks/exams/assignments by urgency and deadline.
    Returns suggestions only (never mutates user DB without explicit confirmation).
    """
    free_slots = find_free_slots(user.id, target_date)
    priority_weights = {"urgent": 4, "high": 3, "medium": 2, "low": 1}

    pending_tasks = Task.query.filter(
        Task.user_id == user.id,
        Task.status.in_(["pending", "in_progress", "postponed"]),
    ).all()

    def task_score(t: Task) -> tuple:
        p_weight = priority_weights.get(t.priority, 2)
        overdue = 1 if (t.due_date and t.due_date <= target_date) else 0
        due_key = t.due_date or "9999-12-31"
        return (-overdue, -p_weight, due_key, -t.postpone_count)

    pending_tasks.sort(key=task_score)

    candidates: list[dict] = []
    # Include upcoming exams / assignments for students
    if user.user_type == "student":
        exams = Examination.query.filter(
            Examination.user_id == user.id,
            Examination.exam_date >= target_date,
        ).order_by(Examination.exam_date.asc()).limit(3).all()
        for ex in exams:
            days_left = (date.fromisoformat(ex.exam_date) - date.fromisoformat(target_date)).days
            if days_left <= 14:
                candidates.append(
                    {
                        "title": f"Revision: {ex.title}",
                        "duration": 60,
                        "category": "Study",
                        "block_type": "study",
                        "reason": f"Exam in {days_left} day(s) on {ex.exam_date} (current readiness {ex.readiness_pct}%).",
                        "task_id": None,
                    }
                )
        assignments = Assignment.query.filter(
            Assignment.user_id == user.id,
            Assignment.status != "completed",
        ).order_by(Assignment.due_date.asc()).limit(3).all()
        for asgn in assignments:
            candidates.append(
                {
                    "title": f"Assignment: {asgn.title}",
                    "duration": 45,
                    "category": "Study",
                    "block_type": "study",
                    "reason": f"Due {asgn.due_date} ({asgn.priority} priority).",
                    "task_id": None,
                }
            )

    for t in pending_tasks[:8]:
        dur = min(max(int(t.estimated_minutes or 30), 20), 90)
        reason_parts = [f"{t.priority.title()} priority"]
        if t.due_date:
            reason_parts.append(f"due {t.due_date}")
        if t.postpone_count > 0:
            reason_parts.append(f"postponed {t.postpone_count}x earlier")
        candidates.append(
            {
                "title": t.title,
                "duration": dur,
                "category": t.category or "General",
                "block_type": "task",
                "reason": ", ".join(reason_parts) + ".",
                "task_id": t.id,
            }
        )

    # Add wellness break if user has not logged exercise today
    today_ex = ExerciseLog.query.filter_by(user_id=user.id, log_date=target_date).count()
    if today_ex == 0:
        candidates.append(
            {
                "title": "Walk / Active Movement Break",
                "duration": 30,
                "category": "Exercise",
                "block_type": "exercise",
                "reason": "No physical activity logged yet for today.",
                "task_id": None,
            }
        )

    # Place candidates cleanly into available free slots with 10-min buffer breaks
    suggestions: list[dict] = []
    slot_idx = 0
    cursor = _to_mins(free_slots[0]["start_time"]) if free_slots else None

    for item in candidates:
        while slot_idx < len(free_slots):
            slot_end = _to_mins(free_slots[slot_idx]["end_time"])
            if cursor is None:
                cursor = _to_mins(free_slots[slot_idx]["start_time"])
            if cursor + item["duration"] <= slot_end:
                suggestions.append(
                    {
                        "title": item["title"],
                        "activity_date": target_date,
                        "start_time": _to_hhmm(cursor),
                        "end_time": _to_hhmm(cursor + item["duration"]),
                        "duration_minutes": item["duration"],
                        "category": item["category"],
                        "block_type": item["block_type"],
                        "reason": item["reason"],
                        "linked_task_id": item["task_id"],
                    }
                )
                cursor += item["duration"] + 10  # 10-minute recovery break
                break
            else:
                slot_idx += 1
                cursor = _to_mins(free_slots[slot_idx]["start_time"]) if slot_idx < len(free_slots) else None

    return {
        "engine": "deterministic_rule_engine",
        "target_date": target_date,
        "free_slots": free_slots,
        "suggestions": suggestions,
        "requires_confirmation": True,
    }


def get_daily_recommendations_and_checklist(user: User, target_date: str) -> dict:
    """Compute remaining calorie, protein, water, exercise, and task budgets + smart checklist."""
    meals = MealLog.query.filter_by(user_id=user.id, log_date=target_date).all()
    kcal_used = round(sum(float(m.calories or 0) for m in meals), 1)
    protein_used = round(sum(float(m.protein_g or 0) for m in meals), 1)
    water_used = sum(w.amount_ml for w in WaterLog.query.filter_by(user_id=user.id, log_date=target_date).all())
    ex_mins_used = sum(e.duration_minutes for e in ExerciseLog.query.filter_by(user_id=user.id, log_date=target_date).all())

    rem_kcal = max(0, round(user.daily_calorie_target - kcal_used))
    rem_protein = max(0, round(user.daily_protein_target - protein_used))
    rem_water = max(0, user.daily_water_target_ml - water_used)
    rem_exercise = max(0, user.daily_exercise_target_minutes - ex_mins_used)

    checklist = []
    if rem_water > 0:
        glasses = max(1, round(rem_water / 250))
        checklist.append({"item": f"Drink {glasses} more glass(es) of water ({rem_water} ml left)", "tag": "Hydration"})
    if rem_protein >= 20:
        checklist.append(
            {
                "item": f"Add ~{rem_protein}g protein to reach your daily target",
                "tag": "Nutrition",
            }
        )
    if rem_kcal > 400:
        checklist.append(
            {
                "item": f"Remaining calorie budget: {rem_kcal} kcal for balanced meals today",
                "tag": "Meal Plan",
            }
        )
    if rem_exercise > 0:
        checklist.append({"item": f"Plan {rem_exercise} min of physical activity today", "tag": "Movement"})

    pending_urgent = Task.query.filter(
        Task.user_id == user.id,
        Task.status.in_(["pending", "in_progress"]),
        Task.priority.in_(["urgent", "high"]),
    ).limit(3).all()
    for t in pending_urgent:
        checklist.append({"item": f"Complete high-priority task: {t.title}", "tag": "Productivity"})

    if not checklist:
        checklist.append({"item": "All core daily wellness and priority targets are on track today!", "tag": "Balanced"})

    return {
        "budgets": {
            "calories_used": kcal_used,
            "calories_target": user.daily_calorie_target,
            "calories_remaining": rem_kcal,
            "protein_used": protein_used,
            "protein_target": user.daily_protein_target,
            "protein_remaining": rem_protein,
            "water_used_ml": water_used,
            "water_target_ml": user.daily_water_target_ml,
            "water_remaining_ml": rem_water,
            "exercise_used_minutes": ex_mins_used,
            "exercise_target_minutes": user.daily_exercise_target_minutes,
            "exercise_remaining_minutes": rem_exercise,
        },
        "checklist": checklist,
    }


def answer_assistant_query(user: User, prompt_text: str, target_date: str) -> dict:
    """
    Context-aware AI Life Assistant responder.
    Uses live authorized DB context + optional Groq/OpenAI API if configured,
    with full deterministic rule-based fallback.
    """
    q = (prompt_text or "").strip().lower()
    recs = get_daily_recommendations_and_checklist(user, target_date)
    sched = generate_schedule_suggestions(user, target_date)
    budgets = recs["budgets"]

    pending_tasks = Task.query.filter(
        Task.user_id == user.id, Task.status.in_(["pending", "in_progress", "postponed"])
    ).all()
    overdue_tasks = [t for t in pending_tasks if t.due_date and t.due_date < target_date]
    postponed_tasks = sorted([t for t in pending_tasks if t.postpone_count > 0], key=lambda x: -x.postpone_count)
    goals = Goal.query.filter_by(user_id=user.id, status="active").all()

    # Build grounded context summary for either optional LLM or rule-based engine
    context_summary = (
        f"User: {user.full_name} ({user.user_type} mode). Date: {target_date}. "
        f"Pending tasks: {len(pending_tasks)}, Overdue: {len(overdue_tasks)}. "
        f"Calories: {budgets['calories_used']}/{budgets['calories_target']} kcal "
        f"(remaining {budgets['calories_remaining']} kcal), Protein: {budgets['protein_used']}/{budgets['protein_target']}g. "
        f"Water: {budgets['water_used_ml']}/{budgets['water_target_ml']} ml. "
        f"Exercise: {budgets['exercise_used_minutes']}/{budgets['exercise_target_minutes']} min. "
        f"Free slots today: {len(sched['free_slots'])}. Active goals: {len(goals)}."
    )

    groq_key = current_app.config.get("GROQ_API_KEY", "").strip()
    if groq_key:
        try:
            from groq import Groq

            client = Groq(api_key=groq_key)
            completion = client.chat.completions.create(
                model=current_app.config.get("AI_MODEL", "llama-3.1-8b-instant"),
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are SmartLife OS AI Life Assistant. Be practical, accurate, concise, and encouraging. "
                            "Never diagnose medical conditions. Never fabricate numbers outside the user's real stats below.\n"
                            f"LIVE USER CONTEXT: {context_summary}\n"
                            f"SUGGESTED SCHEDULE BLOCKS: {sched['suggestions'][:5]}"
                        ),
                    },
                    {"role": "user", "content": prompt_text},
                ],
                temperature=0.4,
                max_tokens=380,
            )
            reply = completion.choices[0].message.content
            return {
                "reply": reply,
                "mode": "groq_llm",
                "suggestions": sched["suggestions"],
                "budgets": budgets,
                "checklist": recs["checklist"],
            }
        except Exception as exc:
            logger.warning("Groq API unavailable, falling back to deterministic engine: %s", exc)

    # Deterministic, transparent rule-based responses grounded in real DB data
    if "free" in q or "slot" in q or "time" in q:
        if sched["free_slots"]:
            slot_lines = [f"- {s['start_time']} to {s['end_time']} ({s['duration_minutes']} min)" for s in sched["free_slots"]]
            reply = "Here are your open time windows today based on your timetable:\n" + "\n".join(slot_lines)
        else:
            reply = "Your timetable is fully booked for today. Consider postponing a low-priority block to create breathing room."
    elif "postponed" in q:
        if postponed_tasks:
            lines = [f"- {t.title} (postponed {t.postpone_count}x, priority: {t.priority})" for t in postponed_tasks[:5]]
            reply = "Frequently postponed tasks:\n" + "\n".join(lines) + "\nTip: Break the top item into a 25-minute Focus Mode sprint."
        else:
            reply = "Great news — none of your pending tasks have been repeatedly postponed."
    elif "exam" in q or "study" in q or "revision" in q:
        exams = Examination.query.filter_by(user_id=user.id).order_by(Examination.exam_date.asc()).all()
        if exams:
            lines = [f"- {e.title} on {e.exam_date} (readiness {e.readiness_pct}%)" for e in exams[:4]]
            reply = "Upcoming exam countdown:\n" + "\n".join(lines) + "\nI've prioritized revision slots in your suggested schedule."
        else:
            reply = "No upcoming exams are currently listed. Add exams in Student Mode so I can build a revision schedule."
    elif "meal" in q or "calorie" in q or "protein" in q or "food" in q or "water" in q or "budget" in q:
        reply = (
            f"Today's remaining wellness budget:\n"
            f"- Calories: {budgets['calories_remaining']} kcal left ({budgets['calories_used']} / {budgets['calories_target']} kcal)\n"
            f"- Protein: {budgets['protein_remaining']}g left ({budgets['protein_used']} / {budgets['protein_target']}g)\n"
            f"- Hydration: {budgets['water_remaining_ml']} ml left ({budgets['water_used_ml']} / {budgets['water_target_ml']} ml)\n"
            f"- Exercise: {budgets['exercise_used_minutes']} / {budgets['exercise_target_minutes']} min"
        )
    elif "goal" in q:
        if goals:
            lines = [f"- {g.title}: {g.progress_pct}% complete (target {g.target_date})" for g in goals[:5]]
            reply = "Your active goals:\n" + "\n".join(lines)
        else:
            reply = "You have no active goals yet. Create a weekly or monthly goal and link tasks to track steady progress."
    else:
        lines = [
            f"Here is your live SmartLife OS snapshot for {target_date}:",
            f"- Tasks pending: {len(pending_tasks)} ({len(overdue_tasks)} overdue)",
            f"- Remaining calories: {budgets['calories_remaining']} kcal | Water left: {budgets['water_remaining_ml']} ml",
            f"- Open schedule blocks: {len(sched['free_slots'])}",
        ]
        if sched["suggestions"]:
            lines.append("Top suggested blocks (ready to review & confirm):")
            for s in sched["suggestions"][:3]:
                lines.append(f"  * {s['start_time']}-{s['end_time']}: {s['title']} ({s['reason']})")
        reply = "\n".join(lines)

    return {
        "reply": reply,
        "mode": "rule_based_engine",
        "suggestions": sched["suggestions"],
        "budgets": budgets,
        "checklist": recs["checklist"],
    }
