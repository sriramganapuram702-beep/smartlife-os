# SmartLife OS — One Platform. Your Entire Life.

An interconnected, AI-powered personal life-management, productivity, academics, wellness, and analytics ecosystem built with **Python, Flask, SQLAlchemy, Bootstrap 5, Chart.js, Pandas, and PWA capabilities**.

---

## 1. Architecture Overview

SmartLife OS is structured into modular layers so every life module communicates cleanly without duplicating records:

- **`app.py` & `config.py`**: Flask application factory, security headers, persistent 30-day HTTP-only session cookies, CSRF protection, and environment-aware database routing (`DATABASE_URL` PostgreSQL for 24/7 cloud persistence or local SQLite fallback).
- **`api/index.py` & `vercel.json`**: Ready-to-deploy Vercel Python serverless WSGI entrypoint.
- **`models/` (`user.py`, `planning.py`, `academic.py`, `wellness.py`, `growth.py`)**: Normalized SQLAlchemy relational tables with strict `user_id` ownership, foreign keys, indexes, and cascade rules.
- **`services/`**:
  - `email_service.py` & `otp_service.py`: Real SMTP TLS/SSL (and Resend API) 6-digit OTP delivery, hashed OTP storage, 10-minute expiration, 60-second resend cooldown, and 5-attempt lockout.
  - `ai_service.py`: Deterministic rule-based daily schedule generator (respects fixed timetable blocks, avoids overlaps, prioritizes deadlines/postponed tasks, adds breaks) + optional Groq LLM conversational enhancement. Never modifies DB without explicit user confirmation.
  - `analytics_service.py`: Pandas-powered daily/weekly/monthly/yearly reports and Time Audit (deduplicated across linked tasks, timetable, and focus sessions).
  - `notification_service.py`: Duplicate-free reminder evaluation, habit streak math, digital wellbeing over-limit alerts, and milestone achievements.
  - `export_service.py`: JSON, CSV, and RFC 5545 `.ics` calendar exports.
- **`routes/`**: 16 modular Flask Blueprints covering Auth, Onboarding, Dashboard, My Day, Tasks, Timetable, Student Hub, Meals/Water, Exercise, Habits, Sleep, Digital Wellbeing, Goals/Achievements, Reminders/Notifications, Focus Mode, Analytics/Time Audit, Journal, AI Assistant, Settings, and Dual-Tier Sync (`/api/sync/hydrate` & `/api/sync/state`).
- **`static/`**: Light & Dark SaaS design system (`smartlife.css`), PWA manifest (`manifest.webmanifest`), Service Worker (`sw.js`), and WhatsApp/IG Story streak card generator (`share_card.js`).

---

## 2. Database Relationships

1. **Ownership & Security**: Every private table (`tasks`, `timetable`, `my_day_activities`, `meals`, `water_logs`, `exercise`, `habits`, `sleep_records`, `entertainment_logs`, `goals`, `reminders`, `journal_entries`, `focus_sessions`, `subjects`, etc.) carries a foreign key `user_id -> users.id` with `ON DELETE CASCADE`. Every route scopes queries by `current_user.id`.
2. **Interconnected Planning**:
   - `my_day_activities` links optionally to `tasks.id` and `timetable.id` so completing a My Day item updates linked records without duplicating them.
   - `tasks` links optionally to `subjects.id` and `goals.id`, plus supports `subtasks`, `task_dependencies`, and `task_history`.
   - `daily_submissions` archives end-of-day summaries permanently (`uq_daily_submission_user_date`) for Forever Calendar History.
   - `habits` -> `habit_logs` enforces one log per habit per local date (`uq_habit_log_date`).
   - `goals` -> `goal_milestones` automatically recalculates goal completion percentage.

---

## 3. Setup & Execution Instructions

### Local Development
1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Copy `.env.example` to `.env` and set your secrets (`SECRET_KEY`, optional `SMTP_EMAIL` & `SMTP_PASSWORD` for real OTP emails, optional `GROQ_API_KEY`).
3. Run the application:
   ```bash
   python app.py
   ```
   Open `http://127.0.0.1:5000` in your browser.

### Running Tests
```bash
pytest -v
```

### 24/7 Cloud Deployment (Vercel + Managed Postgres)
1. Provision a PostgreSQL database (e.g., Neon or Supabase) and set `DATABASE_URL` in Vercel Environment Variables so user data persists permanently across serverless invocations.
2. Set `SECRET_KEY`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_EMAIL`, and `SMTP_PASSWORD` (e.g., Gmail App Password) in Vercel Environment Variables.
3. Deploy via GitHub integration or `vercel --prod`.
