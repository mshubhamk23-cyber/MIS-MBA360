# MBA360° — Working MIS Web Application

A student development platform for the IIM Raipur MIS project. It implements the three pillars from the MBA360° concept: **Learn, Career, and Well-being**. The MIS cycle is student input → storage → processing → dashboards/recommendations → feedback.

## Quick start

1. Install **Python 3.10+**.
2. Open a terminal in this folder.
3. (Recommended) Create and activate a virtual environment:
   ```bash
   python -m venv .venv
   # Windows PowerShell: .venv\Scripts\Activate.ps1
   # macOS/Linux: source .venv/bin/activate
   ```
4. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
5. Launch the web app:
   ```bash
   uvicorn app:app --reload --host 127.0.0.1 --port 8000
   ```
6. Visit **http://127.0.0.1:8000** in your browser. Click **Create an account** to register. No external accounts or API keys are needed.

## What works

- Registration and login, password hashing (PBKDF2-SHA256), HttpOnly session cookies and logout.
- SQLite persistence with student-scoped records.
- Edit your student profile with academic stage, prior experience, target role, industry, next milestone, weekly availability and career goal.
- Add, review, and delete courses, projects, certifications and other learning activities. Log skill evidence and hours.
- Wellness check-ins for sleep, exercise, stress and mood. Repeat a date to update it.
- Track personal action plans and completion.
- Rule-based practical exercises for seven MBA career tracks, including Product Management.
- Monthly dashboard, monthly reporting, downloadable **PDF reports**, and a CSV export.
- Responsive desktop/mobile layout.

## How the recommendations work

The career tracks in `career.py` also serve as learning focus areas. Overview and Reports show the selected track even when its activity count is zero. Existing entries labelled Leadership or General are displayed under General Management.

The roadmap compares the selected track's target skills with case-insensitive skill labels from the learning log. It prioritizes a missing skill named in the career goal and suggests two or three exercises with concrete outputs, using the other profile details to tailor the context and time commitment. Once all target skills have evidence, it suggests a portfolio case study. Recommendations appear in Overview and Career. Reports and PDF downloads summarize recorded progress. Historical reports use the current career track and show skill evidence logged through the selected month. Action completion is labelled as current.

## Data storage

By default, data lives in `mba360.sqlite3` in this directory and is auto-created on first launch. To use an existing database, stop the old app, back up its database, and place a copy in this directory or set `MBA360_DB_PATH` before launching. The new app creates the student profile table automatically and retains existing accounts and records. The source package includes no student database.

## Architecture

```
Browser (HTML/CSS/JS) → FastAPI REST API → SQLite database
                                     ↘ Rule-based recommendation engine
                                     ↘ PDF report generation (ReportLab)
```

## Scope and deployment considerations

This is a **working local / small-group academic MVP**, not a production-hardened campus platform. For Internet-facing deployment, configure HTTPS and trusted hosts, add rate limiting, email verification, account recovery, CSRF controls appropriate to your hosting setup, monitoring, backups and privacy/retention policies. Avoid storing real sensitive student data until those safeguards are reviewed. SQLite is appropriate for a demo or light use; a campus-wide deployment should consider a managed PostgreSQL service. Keep source and database backups, and do not commit `mba360.sqlite3` to Git.

**Privacy:** The app allows students to record wellness data voluntarily. It does not diagnose health conditions, guarantee placements or give medical advice. The monthly report reflects available entries only; missing logs are not proof of missing skills.

## API docs

While the server runs, open **http://127.0.0.1:8000/docs** to browse the REST API.
