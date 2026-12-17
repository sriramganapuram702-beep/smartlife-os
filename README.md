# ✨ SmartLife OS — One Platform. Your Entire Life.

[![Live 24/7 App](https://img.shields.io/badge/LIVE%2024%2F7%20APP-SMARTLIFE--OS--OLIVE.VERCEL.APP-10b981?style=for-the-badge&logo=vercel&logoColor=white)](https://smartlife-os-olive.vercel.app)
![Python](https://img.shields.io/badge/PYTHON-3.13-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/FLASK-3.1-000000?style=for-the-badge&logo=flask&logoColor=white)
![Bootstrap](https://img.shields.io/badge/BOOTSTRAP-5.3-7952B3?style=for-the-badge&logo=bootstrap&logoColor=white)
![Neon Postgres](https://img.shields.io/badge/NEON-POSTGRES-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)

> 🌐 **Live 24/7 Website:** https://smartlife-os-olive.vercel.app  
> SmartLife OS is deployed 24/7 on Vercel's cloud platform backed by Neon Serverless Postgres and real-time 6-digit email OTP verification delivered straight to your phone and desktop Gmail!

---

## ✨ Features

- 🤖 **Auth-Gated AI Life Assistant & Smart Planner:**
  - Floating AI chatbot available only after signing in, grounded in your live tasks, timetable blocks, exam countdowns, and daily wellness budgets.
  - Deterministic rule-based scheduling engine respects fixed commitments, detects free time slots, avoids overlaps, adds breaks, and requires explicit confirmation before saving (with optional Groq LLM enhancement).
- 📱 **Progressive Web App (PWA) & Mobile Installation:**
  - Installable directly to Android/iOS home screens via Chrome/Safari without an app store (`manifest.webmanifest` + Service Worker `sw.js`), opening in standalone mode with native app icons.
- 🔒 **30-Day Persistent Login & Strict Multi-User Isolation:**
  - Long-lived HTTP-only session cookies keep you signed in across days and device reboots until you click **Log Out**, while strict `user_id` ownership isolates every user's private records.
- 🔐 **Real Email OTP Authentication:**
  - Live 6-digit OTP verification and password reset powered by Gmail SMTP (`TLS`) + Resend fallback, featuring 10-minute expiration, 60-second resend cooldown, 5-attempt lockouts, and salted password hashing.
- 🎯 **Personalized Onboarding (Student & General Modes):**
  - First-time onboarding configures Student Mode or General User Mode along with custom daily targets (Calories, Protein, Water, Exercise, Sleep, and Study hours).
- 📊 **Customizable Dashboard & Global Search:**
  - Show, hide, reorder, or reset dashboard widgets; view real database KPIs in your local `YYYY-MM-DD` timezone; and press `Ctrl+K` to search across tasks, subjects, assignments, goals, habits, journal, and reminders.
- ☀️ **My Day & Forever Calendar History:**
  - Organize Morning, Afternoon, Evening, and Night routines linked to tasks and timetable without duplicating records, and click **Submit & Archive Day** to save a permanent snapshot into Forever Calendar History.
- ✅ **Advanced Task Management & Smart Timetable:**
  - Priorities (`low`, `medium`, `high`, `urgent`), subtasks, task dependencies, recurring tasks, bulk actions, Day/Week/Month timetable views, overlap conflict warnings, and `.ics` calendar export.
- 🎓 **Student Academic Hub:**
  - Manage subjects, weekly class schedules, assignments/projects, exam countdowns, and logged study/revision sessions.
- 🍽️ **Meals, Hydration, Exercise, Habits, Sleep & Digital Wellbeing:**
  - Track daily meals, optional macros, fruits/vegetables, and quick water intake (isolated so logging water or exercise never overwrites meals).
  - Log workouts, build daily/weekly habits with 14-day history, track sleep consistency, set personal screen-time limits, and generate **7/14/30-day shareable streak cards** for WhatsApp and Instagram Stories.
- 📈 **Pandas Analytics, Time Audit, Focus Mode & Private Journal:**
  - Daily/Weekly/Monthly/Yearly Chart.js visualizations, deduplicated Time Audit across categories, distraction-reduced Focus timer, private daily reflections, and full JSON/CSV data export.
- 🌓 **Dark / Light Mode:**
  - Clean SaaS UI with responsive mobile navigation, smooth gradient hover/touch highlights, and instant theme persistence.

---

## 🛠️ Tech Stack

- **Framework:** Python 3.13 + Flask 3.1 (Modular Blueprints)
- **Frontend:** HTML5, CSS3, Vanilla JavaScript, Bootstrap 5.3, Bootstrap Icons
- **Charts & Analytics:** Chart.js 4 + Pandas
- **Database:** Neon Serverless PostgreSQL (Production) / SQLite (Local Dev) via SQLAlchemy 2 ORM
- **Auth & Security:** Flask-Login, Flask-WTF (CSRF), Werkzeug Salted Hashing
- **Email Delivery:** Gmail SMTP (`TLS`) + Resend integration
- **Testing:** Pytest (automated auth, isolation, persistence & scheduling tests)
- **Hosting:** Vercel Cloud (24/7 Uptime)

---

## 🚀 Live Access & Quick Start

### 🌐 Access Live (No Installation Needed)
Visit **https://smartlife-os-olive.vercel.app** from any phone, tablet, or PC.

### Local Development

1. **Clone the repository:**
   ```bash
   git clone https://github.com/sriramganapuram702-beep/smartlife-os.git
   cd smartlife-os
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements-dev.txt
   ```

3. **Configure environment variables:**
   Copy `.env.example` to `.env` and fill in `SECRET_KEY` (and optional `SMTP_EMAIL` / `SMTP_PASSWORD` or `DATABASE_URL`).

4. **Run the development server:**
   ```bash
   python app.py
   ```
   Open `http://127.0.0.1:5000` in your browser.

5. **Run the automated test suite:**
   ```bash
   pytest -v
   ```
