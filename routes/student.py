"""Student Mode Academic Hub: Subjects, Classes, Assignments, Exams, Study Sessions."""
from __future__ import annotations

from datetime import date

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from database import db
from models.academic import Assignment, ClassSchedule, Examination, StudySession, Subject
from models.planning import Task
from services.date_utils import get_local_date_str
from services.notification_service import evaluate_achievements

student_bp = Blueprint("student", __name__, url_prefix="/student")


@student_bp.route("/")
@login_required
def index():
    today_str = get_local_date_str(current_user)
    today_d = date.fromisoformat(today_str)

    subjects = Subject.query.filter_by(user_id=current_user.id).all()
    classes = ClassSchedule.query.filter_by(user_id=current_user.id).order_by(
        ClassSchedule.day_of_week.asc(), ClassSchedule.start_time.asc()
    ).all()
    assignments = Assignment.query.filter_by(user_id=current_user.id).order_by(Assignment.due_date.asc()).all()
    exams = Examination.query.filter_by(user_id=current_user.id).order_by(Examination.exam_date.asc()).all()
    sessions = StudySession.query.filter_by(user_id=current_user.id).order_by(StudySession.session_date.desc()).limit(25).all()

    subject_map = {s.id: s for s in subjects}
    subject_stats = []
    for s in subjects:
        mins = sum(ss.duration_minutes for ss in sessions if ss.subject_id == s.id)
        pending_asgn = sum(1 for a in assignments if a.subject_id == s.id and a.status != "completed")
        subject_stats.append(
            {
                "subject": s,
                "hours_logged": round(mins / 60.0, 2),
                "pending_assignments": pending_asgn,
            }
        )

    exam_cards = []
    for ex in exams:
        days_left = (date.fromisoformat(ex.exam_date) - today_d).days
        exam_cards.append({"exam": ex, "days_left": days_left})

    total_study_hours = round(sum(ss.duration_minutes for ss in StudySession.query.filter_by(user_id=current_user.id).all()) / 60.0, 2)

    return render_template(
        "student.html",
        today_str=today_str,
        subjects=subjects,
        subject_map=subject_map,
        subject_stats=subject_stats,
        classes=classes,
        assignments=assignments,
        exam_cards=exam_cards,
        sessions=sessions,
        total_study_hours=total_study_hours,
    )


@student_bp.route("/subjects/add", methods=["POST"])
@login_required
def add_subject():
    name = (request.form.get("name") or "").strip()
    if not name:
        flash("Subject name is required.", "danger")
        return redirect(url_for("student.index"))
    db.session.add(
        Subject(
            user_id=current_user.id,
            name=name,
            code=request.form.get("code", ""),
            instructor=request.form.get("instructor", ""),
            target_hours_weekly=float(request.form.get("target_hours_weekly", 5) or 5),
            color=request.form.get("color", "#4f46e5"),
            notes=request.form.get("notes", ""),
        )
    )
    db.session.commit()
    flash("Subject added.", "success")
    return redirect(url_for("student.index"))


@student_bp.route("/classes/add", methods=["POST"])
@login_required
def add_class():
    subj_id = request.form.get("subject_id", type=int)
    if not subj_id or not Subject.query.filter_by(id=subj_id, user_id=current_user.id).first():
        flash("Please select a valid subject.", "danger")
        return redirect(url_for("student.index"))
    db.session.add(
        ClassSchedule(
            user_id=current_user.id,
            subject_id=subj_id,
            day_of_week=int(request.form.get("day_of_week", 0)),
            start_time=request.form.get("start_time", "09:00"),
            end_time=request.form.get("end_time", "10:00"),
            room=request.form.get("room", ""),
            instructor=request.form.get("instructor", ""),
        )
    )
    db.session.commit()
    flash("Class added to weekly timetable.", "success")
    return redirect(url_for("student.index"))


@student_bp.route("/assignments/add", methods=["POST"])
@login_required
def add_assignment():
    title = (request.form.get("title") or "").strip()
    due_date = request.form.get("due_date") or get_local_date_str(current_user)
    if not title:
        flash("Assignment title is required.", "danger")
        return redirect(url_for("student.index"))
    subj_id = request.form.get("subject_id", type=int)
    asgn = Assignment(
        user_id=current_user.id,
        subject_id=subj_id,
        title=title,
        description=request.form.get("description", ""),
        item_type=request.form.get("item_type", "assignment"),
        due_date=due_date,
        due_time=request.form.get("due_time", "23:59"),
        priority=request.form.get("priority", "medium"),
    )
    db.session.add(asgn)
    # Mirror deadline into Task queue if requested
    if request.form.get("sync_task") == "on":
        db.session.add(
            Task(
                user_id=current_user.id,
                title=f"[{asgn.item_type.title()}] {title}",
                category="Study",
                priority=asgn.priority,
                due_date=due_date,
                subject_id=subj_id,
            )
        )
    db.session.commit()
    flash("Assignment saved.", "success")
    return redirect(url_for("student.index"))


@student_bp.route("/assignments/<int:asgn_id>/complete", methods=["POST"])
@login_required
def complete_assignment(asgn_id: int):
    asgn = Assignment.query.filter_by(id=asgn_id, user_id=current_user.id).first_or_404()
    asgn.status = "completed" if asgn.status != "completed" else "pending"
    asgn.progress_pct = 100 if asgn.status == "completed" else 0
    db.session.commit()
    return redirect(url_for("student.index"))


@student_bp.route("/exams/add", methods=["POST"])
@login_required
def add_exam():
    title = (request.form.get("title") or "").strip()
    exam_date = request.form.get("exam_date") or get_local_date_str(current_user)
    if not title:
        flash("Exam title is required.", "danger")
        return redirect(url_for("student.index"))
    db.session.add(
        Examination(
            user_id=current_user.id,
            subject_id=request.form.get("subject_id", type=int),
            title=title,
            exam_date=exam_date,
            start_time=request.form.get("start_time", "09:00"),
            location=request.form.get("location", ""),
            syllabus_notes=request.form.get("syllabus_notes", ""),
            readiness_pct=max(0, min(100, int(request.form.get("readiness_pct", 25) or 25))),
        )
    )
    db.session.commit()
    flash("Examination scheduled.", "success")
    return redirect(url_for("student.index"))


@student_bp.route("/study/add", methods=["POST"])
@login_required
def add_study_session():
    dur = max(5, int(request.form.get("duration_minutes", 45) or 45))
    today_str = get_local_date_str(current_user, request.form.get("session_date"))
    db.session.add(
        StudySession(
            user_id=current_user.id,
            subject_id=request.form.get("subject_id", type=int),
            session_date=today_str,
            duration_minutes=dur,
            topic=request.form.get("topic", ""),
            session_type=request.form.get("session_type", "study"),
            notes=request.form.get("notes", ""),
        )
    )
    db.session.commit()
    evaluate_achievements(current_user.id, today_str)
    flash(f"Logged {dur} min study session.", "success")
    return redirect(url_for("student.index"))
