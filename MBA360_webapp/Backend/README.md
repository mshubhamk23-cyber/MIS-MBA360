# MBA360° — Working MIS Web Application

A student development platform for the IIM Raipur MIS project. It implements the three pillars from the MBA360° concept: **Learn, Career, and Well-being**. The MIS cycle is student input → storage → processing → dashboards/recommendations → feedback.

## Quick start

1. Install **Python 3.10+**.
2. Open a terminal in `MBA360_webapp`, the folder containing `Frontend` and `Backend`.
3. (Recommended) Create and activate a virtual environment:
   ```bash
   python -m venv .venv
   # Windows PowerShell: .venv\Scripts\Activate.ps1
   # macOS/Linux: source .venv/bin/activate
   ```
4. Install dependencies:
   ```bash
   pip install -e .
   ```
5. Launch the web app:
   ```bash
   uvicorn Backend.app:app --reload --host 127.0.0.1 --port 8000
   ```
6. Visit **http://127.0.0.1:8000** in your browser. Click **Create an account** to register. No external accounts or API keys are needed.

## What works

- Registration and login, password hashing (PBKDF2-SHA256), HttpOnly session cookies and logout.
- SQLite persistence with student-scoped records.
- Edit your name, career interest and goal.
- Add, review, and delete courses, projects, certifications and other learning activities. Log skill evidence and hours.
- Wellness check-ins for sleep, exercise, stress and mood. Repeat a date to update it.
- Track personal action plans and completion.
- Automatic rule-based skill-gap suggestions for six MBA career tracks.
- Monthly dashboard, monthly reporting, downloadable **PDF reports**, and a CSV export.
- Responsive desktop/mobile layout.

## How the recommendations work

Each career path has a *sample* list of six target skills in `CAREER_SKILLS` near the top of `app.py`. The engine compares those skill labels with the skills recorded in learning activities (case-insensitive). It suggests activities for up to three missing labels and wellness check-ins if there are fewer than four that month. Rules are illustrative, not evidence of actual skills, eligibility, hiring potential, or medical conditions. Update the target skills with faculty input if needed.

## Data storage

By default, data lives in `Backend/mba360.sqlite3`. This file is auto-created on first launch. To override its location, set `MBA360_DB_PATH` before starting the server. Back up the SQLite database file if you wish to preserve entries between machines or deployments. No sample student data is invented or preloaded.

## Architecture

```
Browser (HTML/CSS/JS) → FastAPI REST API → SQLite database
                                     ↘ Rule-based recommendation engine
                                     ↘ PDF report generation (ReportLab)
```

## Scope and deployment considerations

This is a **working local / small-group academic MVP**, not a production-hardened campus platform. For Internet-facing deployment, configure HTTPS and trusted hosts, add rate limiting, email verification, account recovery, CSRF controls appropriate to your hosting setup, monitoring, backups and privacy/retention policies. Avoid storing real sensitive student data until those safeguards are reviewed. SQLite is appropriate for a demo or light use; a campus-wide deployment should consider a managed PostgreSQL service. Keep source and database backups, and do not commit `mba360.sqlite3` to Git.

**Privacy:** The app allows students to record wellness data voluntarily. It does not diagnose health conditions, guarantee placements or give medical advice. The monthly report reflects available entries only; missing logs are not proof of missing skills.

## Vercel deployment

Import the Git repository in Vercel and set **Root Directory** to `MBA360_webapp` and **Framework Preset** to **FastAPI**. Leave the build command and output directory at their defaults. Connect a managed PostgreSQL database and ensure the deployment has a `DATABASE_URL` or `POSTGRES_URL` environment variable. Redeploy after attaching the database. The app creates its tables when it starts.

PostgreSQL gives all function instances access to the same accounts, sessions and records. Local development defaults to SQLite. An unconfigured Vercel deployment uses temporary SQLite for demos only, which can lose sessions between requests. Records in local or temporary SQLite databases are not copied to PostgreSQL automatically.

## API docs

While the server runs, open **http://127.0.0.1:8000/docs** to browse the REST API.
