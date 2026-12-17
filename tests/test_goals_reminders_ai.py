"""Goals, reminders, analytics/time audit, and AI scheduling tests."""
from __future__ import annotations

from models.growth import Goal, Notification, Reminder
from models.planning import Task, TimetableEntry
from services.analytics_service import build_analytics_report
from tests.conftest import login_as


def test_goals_milestones_and_reminders(client, make_user):
    user = make_user(email="goals@example.com")
    login_as(client, user.email)

    client.post("/goals/create", data={"title": "Finish Flask Project", "goal_type": "weekly", "target_date": "2026-12-25"})
    goal = Goal.query.filter_by(user_id=user.id).first()
    client.post(f"/goals/{goal.id}/milestone", data={"title": "Write tests"})
    ms = goal.milestones[0]
    from database import db

    client.post(f"/goals/milestones/{ms.id}/toggle")
    assert db.session.get(Goal, goal.id).progress_pct == 100

    # Reminder creation & duplicate-free triggering
    client.post(
        "/reminders/create",
        data={"title": "Drink Water", "category": "water", "remind_date": "2026-12-17", "remind_time": "00:01"},
    )
    n1 = client.get("/api/notifications?date=2026-12-17").get_json()
    assert len(n1["notifications"]) >= 1
    count_after_first = Notification.query.filter_by(user_id=user.id, category="reminder").count()
    client.get("/api/notifications?date=2026-12-17")
    count_after_second = Notification.query.filter_by(user_id=user.id, category="reminder").count()
    assert count_after_second == count_after_first


def test_ai_scheduler_confirmation_and_analytics_time_audit(client, app, make_user):
    user = make_user(email="aiplan@example.com")
    login_as(client, user.email)

    # Create fixed class 09:00-11:00 and a pending task
    from database import db

    db.session.add(
        TimetableEntry(
            user_id=user.id,
            title="Fixed Lecture",
            activity_date="2026-12-17",
            start_time="09:00",
            end_time="11:00",
            is_fixed=True,
            block_type="class",
        )
    )
    db.session.add(
        Task(
            user_id=user.id,
            title="Complete Report",
            due_date="2026-12-17",
            priority="urgent",
            estimated_minutes=45,
            status="pending",
        )
    )
    db.session.commit()

    # Must NOT apply without explicit confirmation
    unconfirmed = client.post("/ai/api/apply-schedule", json={"confirmed": False, "blocks": []})
    assert unconfirmed.status_code == 400

    # AI chat produces grounded suggestion outside 09:00-11:00
    chat = client.post("/ai/api/chat", json={"message": "Plan my day", "date": "2026-12-17"}).get_json()
    assert chat["ok"] is True
    assert len(chat["suggestions"]) >= 1
    for sug in chat["suggestions"]:
        assert not (sug["start_time"] < "11:00" and sug["end_time"] > "09:00")

    # Apply with confirmation
    apply_resp = client.post("/ai/api/apply-schedule", json={"confirmed": True, "blocks": chat["suggestions"]})
    assert apply_resp.status_code == 200
    assert apply_resp.get_json()["created_count"] >= 1

    # Analytics report runs cleanly on real DB records
    report = build_analytics_report(user.id, "2026-12-17", period="weekly")
    assert report["summary"]["tasks_total"] == 1
    assert "time_audit" in report
