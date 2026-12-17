"""Academic models for Student Mode: Subjects, Classes, Assignments, Exams, Study Sessions."""
from __future__ import annotations

from database import db
from models.user import utcnow


class Subject(db.Model):
    """Academic subject or course."""

    __tablename__ = "subjects"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False)
    code = db.Column(db.String(32), default="")
    instructor = db.Column(db.String(120), default="")
    target_hours_weekly = db.Column(db.Float, nullable=False, default=5.0)
    color = db.Column(db.String(16), nullable=False, default="#4f46e5")
    notes = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class ClassSchedule(db.Model):
    """Recurring weekly class timetable entry for a subject."""

    __tablename__ = "classes"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False, index=True)
    day_of_week = db.Column(db.Integer, nullable=False)  # 0=Monday .. 6=Sunday
    start_time = db.Column(db.String(5), nullable=False)
    end_time = db.Column(db.String(5), nullable=False)
    room = db.Column(db.String(64), default="")
    instructor = db.Column(db.String(120), default="")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class Assignment(db.Model):
    """Academic assignment or project deliverable."""

    __tablename__ = "assignments"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True, index=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, default="")
    item_type = db.Column(db.String(24), nullable=False, default="assignment")  # assignment | project
    due_date = db.Column(db.String(10), nullable=False, index=True)
    due_time = db.Column(db.String(5), default="23:59")
    priority = db.Column(db.String(16), nullable=False, default="medium")
    status = db.Column(db.String(20), nullable=False, default="pending")  # pending | in_progress | completed
    progress_pct = db.Column(db.Integer, nullable=False, default=0)
    notes = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class Examination(db.Model):
    """Upcoming exam with countdown and readiness tracking."""

    __tablename__ = "examinations"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True, index=True)
    title = db.Column(db.String(200), nullable=False)
    exam_date = db.Column(db.String(10), nullable=False, index=True)
    start_time = db.Column(db.String(5), default="09:00")
    location = db.Column(db.String(120), default="")
    syllabus_notes = db.Column(db.Text, default="")
    readiness_pct = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class StudySession(db.Model):
    """Logged study or revision session linked to a subject."""

    __tablename__ = "study_sessions"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True, index=True)
    session_date = db.Column(db.String(10), nullable=False, index=True)
    duration_minutes = db.Column(db.Integer, nullable=False, default=45)
    topic = db.Column(db.String(200), default="")
    session_type = db.Column(db.String(24), nullable=False, default="study")  # study | revision | practice
    notes = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
