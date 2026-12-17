"""Tests for Habits, Sleep, Digital Wellbeing, Focus Mode, Journal, Achievements, and Global Search."""
from __future__ import annotations

from models.growth import FocusSession, JournalEntry, Notification
from models.wellness import Habit, SleepRecord
from tests.conftest import login_as


def test_habits_sleep_wellbeing_focus_journal_and_search(client, app, make_user):
    user = make_user(email="extra@example.com")
    login_as(client, user.email)

    # Habits & streak
    client.post("/habits/create", data={"name": "Morning Stretch", "category": "Health", "frequency": "daily"})
    h = Habit.query.filter_by(user_id=user.id).first()
    client.post(f"/habits/{h.id}/toggle", data={"log_date": "2026-12-17"})
    assert b"1 day streak" in client.get("/habits").data

    # Sleep
    client.post("/sleep", data={"sleep_date": "2026-12-17", "actual_bedtime": "23:00", "actual_wakeup": "06:30"})
    sl = SleepRecord.query.filter_by(user_id=user.id).first()
    assert sl.duration_hours == 7.5

    # Digital wellbeing over-limit triggers neutral notification
    client.post(
        "/wellbeing",
        data={"log_date": "2026-12-17", "category": "youtube", "duration_minutes": "120", "daily_limit_minutes": "90"},
    )
    assert Notification.query.filter_by(user_id=user.id, category="wellbeing").count() == 1

    # Focus mode completion
    f_resp = client.post("/focus/api/complete", json={"duration_minutes": 25, "break_minutes": 5, "session_date": "2026-12-17"})
    assert f_resp.status_code == 200
    assert FocusSession.query.filter_by(user_id=user.id).count() == 1

    # Journal & Global Search
    client.post(
        "/journal/save",
        data={"entry_date": "2026-12-17", "accomplishments": "Built SmartLife OS", "mood": "Focused"},
    )
    assert JournalEntry.query.filter_by(user_id=user.id).count() == 1

    search = client.get("/api/search?q=Stretch").get_json()
    assert any(r["type"] == "Habit" and r["title"] == "Morning Stretch" for r in search["results"])
