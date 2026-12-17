"""Strict multi-user isolation tests across all private modules."""
from __future__ import annotations

from database import db
from models.growth import Goal, JournalEntry, Reminder
from models.planning import Task, TimetableEntry
from models.wellness import MealLog
from tests.conftest import login_as


def test_user_data_isolation_across_modules(client, app, make_user):
    user_a = make_user(email="alice_iso@example.com", full_name="Alice")
    user_b = make_user(email="bob_iso@example.com", full_name="Bob")

    task_a = Task(user_id=user_a.id, title="Alice Secret Task", due_date="2026-12-17")
    tt_a = TimetableEntry(
        user_id=user_a.id, title="Alice Private Block", activity_date="2026-12-17", start_time="09:00", end_time="10:00"
    )
    goal_a = Goal(user_id=user_a.id, title="Alice Secret Goal", start_date="2026-12-01", target_date="2026-12-31")
    rem_a = Reminder(user_id=user_a.id, title="Alice Secret Reminder", remind_date="2026-12-17", remind_time="12:00")
    journal_a = JournalEntry(user_id=user_a.id, entry_date="2026-12-17", personal_notes="Alice private diary")
    meal_a = MealLog(user_id=user_a.id, log_date="2026-12-17", food_name="Alice Meal", calories=400)
    db.session.add_all([task_a, tt_a, goal_a, rem_a, journal_a, meal_a])
    db.session.commit()

    # Log in as User B
    login_as(client, user_b.email)

    # User B must not see any of User A's records
    assert b"Alice Secret Task" not in client.get("/tasks/").data
    assert b"Alice Private Block" not in client.get("/timetable/").data
    assert b"Alice Secret Goal" not in client.get("/goals").data
    assert b"Alice Secret Reminder" not in client.get("/reminders").data
    assert b"Alice private diary" not in client.get("/journal/").data
    assert b"Alice Meal" not in client.get("/meals?date=2026-12-17").data

    # User B cannot modify or delete User A's records (must 404)
    assert client.post(f"/tasks/{task_a.id}/delete").status_code == 404
    assert client.post(f"/timetable/{tt_a.id}/delete").status_code == 404
    assert client.post(f"/goals/{goal_a.id}/delete").status_code == 404
    assert client.post(f"/reminders/{rem_a.id}/delete").status_code == 404
    assert client.post(f"/journal/{journal_a.id}/delete").status_code == 404
    assert client.post(f"/meals/{meal_a.id}/delete").status_code == 404

    # Search must also stay isolated
    s = client.get("/api/search?q=Alice").get_json()
    assert s["results"] == []
