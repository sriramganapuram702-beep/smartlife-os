"""Tasks, My Day, Forever Calendar History, Timetable conflicts, and Student Mode tests."""
from __future__ import annotations

from models.planning import DailySubmission, Task, TimetableEntry
from tests.conftest import login_as


def test_task_crud_subtasks_and_recurrence(client, app, make_user):
    user = make_user(email="taskuser@example.com")
    login_as(client, user.email)

    resp = client.post(
        "/tasks/create",
        data={
            "title": "Daily Reading",
            "category": "Study",
            "priority": "high",
            "due_date": "2026-12-17",
            "estimated_minutes": "45",
            "repeat_rule": "daily",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"Daily Reading" in resp.data

    t = Task.query.filter_by(user_id=user.id, title="Daily Reading").first()
    assert t is not None

    # Complete recurring task -> spawns next day's clone
    client.post(f"/tasks/{t.id}/status", data={"status": "completed"})
    tasks = Task.query.filter_by(user_id=user.id, title="Daily Reading").all()
    assert len(tasks) == 2
    assert any(item.due_date == "2026-12-18" and item.status == "pending" for item in tasks)


def test_my_day_timetable_and_forever_history(client, app, make_user):
    user = make_user(email="dayuser@example.com")
    login_as(client, user.email)

    # Add My Day activity synced to Timetable
    client.post(
        "/my-day/add",
        data={
            "title": "Morning Revision",
            "activity_date": "2026-12-17",
            "time_of_day": "morning",
            "start_time": "08:00",
            "end_time": "09:30",
            "sync_timetable": "on",
        },
    )
    assert TimetableEntry.query.filter_by(user_id=user.id, title="Morning Revision").count() == 1

    # Overlap warning check on conflicting slot
    conflict_resp = client.post(
        "/timetable/add",
        data={
            "title": "Overlapping Call",
            "activity_date": "2026-12-17",
            "start_time": "09:00",
            "end_time": "10:00",
        },
        follow_redirects=True,
    )
    assert b"Schedule overlap warning" in conflict_resp.data

    # Submit Day to Forever Calendar History
    client.post("/my-day/submit-day", data={"summary_date": "2026-12-17"})
    sub = DailySubmission.query.filter_by(user_id=user.id, summary_date="2026-12-17").first()
    assert sub is not None
    assert sub.my_day_total == 1

    # ICS Export
    ics = client.get("/timetable/export.ics")
    assert ics.status_code == 200
    assert b"BEGIN:VCALENDAR" in ics.data


def test_student_mode_crud(client, make_user):
    user = make_user(email="student1@example.com", user_type="student")
    login_as(client, user.email)

    client.post("/student/subjects/add", data={"name": "Algorithms", "code": "CS301", "target_hours_weekly": "6"})
    client.post("/student/assignments/add", data={"title": "Graph Lab", "due_date": "2026-12-20", "sync_task": "on"})
    client.post("/student/exams/add", data={"title": "Algorithms Final", "exam_date": "2026-12-28"})
    client.post("/student/study/add", data={"duration_minutes": "60", "topic": "Dijkstra"})

    page = client.get("/student/")
    assert b"Algorithms" in page.data
    assert b"Graph Lab" in page.data
    assert b"Algorithms Final" in page.data
