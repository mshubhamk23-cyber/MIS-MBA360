"""MBA360° — student development MIS MVP. Python 3.10+."""
from __future__ import annotations
import csv
import hashlib
import hmac
import io
import os
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from xml.sax.saxutils import escape

from career import (
    ACADEMIC_STAGES, CAREER_SKILLS, EXPERIENCE_LEVELS, LEGACY_AREAS, MILESTONES,
    recommend_steps,
)

BASE = Path(__file__).resolve().parent
DB_PATH = Path(os.getenv('MBA360_DB_PATH', str(BASE / 'mba360.sqlite3')))
app = FastAPI(title='MBA360 API', version='1.0')


def db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys=ON')
    conn.execute('PRAGMA journal_mode=WAL')
    return conn


def init_db():
    with db() as c:
        c.executescript('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL,
            career TEXT NOT NULL DEFAULT 'Consulting', goal TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS sessions (
            token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            expires_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS student_profiles (
            user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
            academic_stage TEXT NOT NULL DEFAULT '',
            experience TEXT NOT NULL DEFAULT '',
            target_role TEXT NOT NULL DEFAULT '',
            preferred_industry TEXT NOT NULL DEFAULT '',
            milestone TEXT NOT NULL DEFAULT '',
            weekly_hours INTEGER
        );
        CREATE TABLE IF NOT EXISTS activities (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            title TEXT NOT NULL, kind TEXT NOT NULL, area TEXT NOT NULL,
            skills TEXT NOT NULL DEFAULT '', hours REAL NOT NULL DEFAULT 0,
            activity_date TEXT NOT NULL, notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS wellness (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            entry_date TEXT NOT NULL, sleep REAL NOT NULL, exercise INTEGER NOT NULL,
            stress INTEGER NOT NULL, mood INTEGER NOT NULL, notes TEXT NOT NULL DEFAULT '',
            UNIQUE(user_id, entry_date)
        );
        CREATE TABLE IF NOT EXISTS actions (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            title TEXT NOT NULL, completed INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        ''')


init_db()


class Credentials(BaseModel):
    email: str
    password: str
    name: str = ''


class Profile(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    career: str
    goal: str = Field(default='', max_length=400)
    academic_stage: Optional[str] = None
    experience: Optional[str] = None
    target_role: Optional[str] = Field(default=None, max_length=80)
    preferred_industry: Optional[str] = Field(default=None, max_length=80)
    milestone: Optional[str] = None
    weekly_hours: Optional[int] = Field(default=None, ge=1, le=40)


class Activity(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    kind: str
    area: str
    skills: str = Field(default='', max_length=400)
    hours: float = Field(default=0, ge=0, le=1000)
    activity_date: str
    notes: str = Field(default='', max_length=1000)


class Wellness(BaseModel):
    entry_date: str
    sleep: float = Field(ge=0, le=24)
    exercise: int = Field(ge=0, le=600)
    stress: int = Field(ge=1, le=5)
    mood: int = Field(ge=1, le=5)
    notes: str = Field(default='', max_length=1000)


class Action(BaseModel):
    title: str = Field(min_length=1, max_length=180)


def valid_date(value):
    try:
        return datetime.strptime(value, '%Y-%m-%d').date().isoformat()
    except (ValueError, TypeError):
        raise HTTPException(422, 'Invalid date, expected YYYY-MM-DD')


def hash_password(password: str):
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac('sha256', password.encode(), salt, 260000)
    return f'{salt.hex()}:{dk.hex()}'


def verify_password(password: str, stored: str):
    try:
        salt, expected = stored.split(':', 1)
        actual = hashlib.pbkdf2_hmac('sha256', password.encode(), bytes.fromhex(salt), 260000)
        return hmac.compare_digest(actual, bytes.fromhex(expected))
    except (ValueError, TypeError):
        return False


def session_user(request: Request):
    token = request.cookies.get('mba360_session')
    if not token:
        raise HTTPException(401, 'Please log in')
    digest = hashlib.sha256(token.encode()).hexdigest()
    with db() as c:
        user = c.execute('''SELECT u.id,u.name,u.email,u.career,u.goal,
            COALESCE(p.academic_stage,'') AS academic_stage, COALESCE(p.experience,'') AS experience,
            COALESCE(p.target_role,'') AS target_role, COALESCE(p.preferred_industry,'') AS preferred_industry,
            COALESCE(p.milestone,'') AS milestone, p.weekly_hours
            FROM sessions s JOIN users u ON u.id=s.user_id
            LEFT JOIN student_profiles p ON p.user_id=u.id
            WHERE s.token_hash=? AND s.expires_at>?''',
            (digest, datetime.now(timezone.utc).isoformat())).fetchone()
    if not user:
        raise HTTPException(401, 'Session expired. Please log in again')
    return dict(user)


def set_session(response: Response, user_id: int, request: Request):
    token = secrets.token_urlsafe(40)
    expires = datetime.now(timezone.utc) + timedelta(days=14)
    with db() as c:
        c.execute('DELETE FROM sessions WHERE expires_at<?', (datetime.now(timezone.utc).isoformat(),))
        c.execute('INSERT INTO sessions VALUES(?,?,?)', (hashlib.sha256(token.encode()).hexdigest(), user_id, expires.isoformat()))
    is_secure = request.url.scheme == 'https' or request.headers.get('x-forwarded-proto') == 'https'
    response.set_cookie('mba360_session', token, max_age=14*86400, httponly=True, secure=is_secure, samesite='lax', path='/')


def safe_write_request(request: Request):
    # Cross-origin HTML forms cannot submit authenticated modifications.
    origin = request.headers.get('origin')
    if origin:
        from urllib.parse import urlsplit
        origin_parts, host_parts = urlsplit(origin), urlsplit(str(request.base_url))
        if (origin_parts.scheme, origin_parts.netloc) != (host_parts.scheme, host_parts.netloc):
            raise HTTPException(403, 'Cross-origin write blocked')


@app.post('/api/register')
def register(data: Credentials, request: Request, response: Response):
    safe_write_request(request)
    name = data.name.strip()
    email = data.email.strip().lower()
    if len(name) < 2 or len(name) > 100 or '@' not in email or len(email) > 254:
        raise HTTPException(422, 'Enter a name and valid email')
    if len(data.password) < 8:
        raise HTTPException(422, 'Password must be at least 8 characters')
    try:
        with db() as c:
            cur = c.execute('INSERT INTO users(name,email,password_hash) VALUES(?,?,?)', (name, email, hash_password(data.password)))
            user_id = cur.lastrowid
    except sqlite3.IntegrityError:
        raise HTTPException(409, 'Email already registered')
    set_session(response, user_id, request)
    return {'ok': True}


@app.post('/api/login')
def login(data: Credentials, request: Request, response: Response):
    safe_write_request(request)
    with db() as c:
        record = c.execute('SELECT id,password_hash FROM users WHERE email=?', (data.email.strip().lower(),)).fetchone()
    if not record or not verify_password(data.password, record['password_hash']):
        raise HTTPException(401, 'Incorrect email or password')
    set_session(response, record['id'], request)
    return {'ok': True}


@app.post('/api/logout')
def logout(request: Request, response: Response):
    safe_write_request(request)
    token = request.cookies.get('mba360_session')
    if token:
        with db() as c:
            c.execute('DELETE FROM sessions WHERE token_hash=?', (hashlib.sha256(token.encode()).hexdigest(),))
    response.delete_cookie('mba360_session', path='/')
    return {'ok': True}


@app.get('/api/me')
def me(request: Request):
    return {
        **session_user(request),
        'career_tracks': list(CAREER_SKILLS),
        'academic_stages': ACADEMIC_STAGES,
        'experience_levels': EXPERIENCE_LEVELS,
        'milestones': MILESTONES,
    }


@app.put('/api/profile')
def profile(data: Profile, request: Request):
    safe_write_request(request)
    u = session_user(request)
    if data.career not in CAREER_SKILLS:
        raise HTTPException(422, 'Invalid career track')
    for value, choices in (
        (data.academic_stage, ACADEMIC_STAGES),
        (data.experience, EXPERIENCE_LEVELS),
        (data.milestone, MILESTONES),
    ):
        if value not in (None, '', *choices):
            raise HTTPException(422, 'Choose a valid profile option')
    with db() as c:
        name = data.name.strip()
        if not name:
            raise HTTPException(422, 'Enter a name')
        c.execute('UPDATE users SET name=?,career=?,goal=? WHERE id=?', (name, data.career, data.goal.strip(), u['id']))
        c.execute('INSERT OR IGNORE INTO student_profiles(user_id) VALUES(?)', (u['id'],))
        updates = data.model_dump(exclude_unset=True, exclude={'name', 'career', 'goal'})
        for key, value in updates.items():
            if key != 'weekly_hours':
                value = (value or '').strip()
            c.execute(f'UPDATE student_profiles SET {key}=? WHERE user_id=?', (value, u['id']))
    return {'ok': True}


@app.get('/api/activities')
def activities(request: Request):
    u = session_user(request)
    with db() as c:
        records = c.execute('SELECT * FROM activities WHERE user_id=? ORDER BY activity_date DESC,id DESC', (u['id'],)).fetchall()
    return [{**dict(x), 'area': LEGACY_AREAS.get(x['area'], x['area'])} for x in records]


@app.post('/api/activities')
def add_activity(data: Activity, request: Request):
    safe_write_request(request)
    u = session_user(request)
    area = LEGACY_AREAS.get(data.area, data.area)
    if data.kind not in ['Course','Certification','Project','Workshop','Competition','Other'] or area not in CAREER_SKILLS:
        raise HTTPException(422, 'Invalid activity category')
    with db() as c:
        cur = c.execute('''INSERT INTO activities(user_id,title,kind,area,skills,hours,activity_date,notes)
            VALUES(?,?,?,?,?,?,?,?)''', (u['id'], data.title.strip(), data.kind, area, data.skills.strip(), data.hours, valid_date(data.activity_date), data.notes.strip()))
        return {'id': cur.lastrowid}


@app.delete('/api/activities/{item_id}')
def delete_activity(item_id: int, request: Request):
    safe_write_request(request)
    u = session_user(request)
    with db() as c:
        cur = c.execute('DELETE FROM activities WHERE id=? AND user_id=?', (item_id, u['id']))
        if not cur.rowcount:
            raise HTTPException(404, 'Activity not found')
    return {'ok': True}


@app.get('/api/wellness')
def get_wellness(request: Request):
    u = session_user(request)
    with db() as c:
        return [dict(x) for x in c.execute('SELECT * FROM wellness WHERE user_id=? ORDER BY entry_date DESC', (u['id'],))]


@app.post('/api/wellness')
def set_wellness(data: Wellness, request: Request):
    safe_write_request(request)
    u = session_user(request)
    with db() as c:
        c.execute('''INSERT INTO wellness(user_id,entry_date,sleep,exercise,stress,mood,notes)
            VALUES(?,?,?,?,?,?,?) ON CONFLICT(user_id,entry_date) DO UPDATE SET
            sleep=excluded.sleep,exercise=excluded.exercise,stress=excluded.stress,
            mood=excluded.mood,notes=excluded.notes''',
            (u['id'],valid_date(data.entry_date),data.sleep,data.exercise,data.stress,data.mood,data.notes.strip()))
    return {'ok': True}


@app.delete('/api/wellness/{item_id}')
def delete_wellness(item_id: int, request: Request):
    safe_write_request(request)
    u = session_user(request)
    with db() as c:
        cur = c.execute('DELETE FROM wellness WHERE id=? AND user_id=?', (item_id,u['id']))
        if not cur.rowcount:
            raise HTTPException(404, 'Check-in not found')
    return {'ok': True}


@app.get('/api/actions')
def get_actions(request: Request):
    u = session_user(request)
    with db() as c:
        return [dict(x) for x in c.execute('SELECT * FROM actions WHERE user_id=? ORDER BY completed,id DESC', (u['id'],))]


@app.post('/api/actions')
def add_action(data: Action, request: Request):
    safe_write_request(request)
    u = session_user(request)
    with db() as c:
        cur = c.execute('INSERT INTO actions(user_id,title) VALUES(?,?)', (u['id'],data.title.strip()))
        return {'id':cur.lastrowid}


@app.patch('/api/actions/{item_id}')
def toggle_action(item_id: int, request: Request):
    safe_write_request(request)
    u = session_user(request)
    with db() as c:
        cur = c.execute('UPDATE actions SET completed=1-completed WHERE id=? AND user_id=?', (item_id,u['id']))
        if not cur.rowcount:
            raise HTTPException(404, 'Action not found')
    return {'ok':True}


@app.delete('/api/actions/{item_id}')
def delete_action(item_id: int, request: Request):
    safe_write_request(request)
    u = session_user(request)
    with db() as c:
        cur = c.execute('DELETE FROM actions WHERE id=? AND user_id=?', (item_id,u['id']))
        if not cur.rowcount:
            raise HTTPException(404, 'Action not found')
    return {'ok':True}


def month_key(month: Optional[str]):
    month = month or datetime.now().strftime('%Y-%m')
    try:
        year_month = datetime.strptime(month, '%Y-%m').date().isoformat()[:7]
    except ValueError:
        raise HTTPException(422,'Invalid month')
    return year_month


def logged_skills(activities):
    return sorted({
        skill.strip().casefold()
        for activity in activities for skill in activity['skills'].split(',')
        if skill.strip()
    })


def generate_report(user, month):
    with db() as c:
        aa = [dict(r) for r in c.execute('SELECT * FROM activities WHERE user_id=? AND substr(activity_date,1,7)=? ORDER BY activity_date DESC',(user['id'],month))]
        ww = [dict(r) for r in c.execute('SELECT * FROM wellness WHERE user_id=? AND substr(entry_date,1,7)=? ORDER BY entry_date DESC',(user['id'],month))]
        evidence = c.execute(
            'SELECT skills FROM activities WHERE user_id=? AND activity_date<=?',
            (user['id'], month + '-31'),
        ).fetchall()
        actions = [dict(r) for r in c.execute('SELECT * FROM actions WHERE user_id=?',(user['id'],))]
    skills = logged_skills(aa)
    track = user['career']
    required = CAREER_SKILLS[track]
    evidence_skills = set(logged_skills(evidence))
    gaps = [skill for skill in required if skill.casefold() not in evidence_skills]
    steps = recommend_steps(user, track, gaps)
    by_area = dict.fromkeys(CAREER_SKILLS, 0)
    for activity in aa:
        area = LEGACY_AREAS.get(activity['area'], activity['area'])
        if area in by_area:
            by_area[area] += 1
    return {
        'month':month,'activities':len(aa),'hours':round(sum(x['hours'] for x in aa),1),
        'skills':skills,'skills_count':len(skills),'career':user['career'],'goal':user['goal'],
        'gaps':gaps,'matched_skills':[skill for skill in required if skill not in gaps],
        'required_skills':required,'recommendations':[step['title'] for step in steps],
        'recommended_steps':steps,
        'wellness_entries':len(ww), 'average_sleep':round(sum(x['sleep'] for x in ww)/len(ww),1) if ww else None,
        'average_stress':round(sum(x['stress'] for x in ww)/len(ww),1) if ww else None,
        'exercise_minutes':sum(x['exercise'] for x in ww), 'by_area':by_area,
        'actions_total':len(actions),'actions_completed':sum(bool(x['completed']) for x in actions),
        'recent_activities':aa[:8], 'wellness_checkins':ww[:8], 'user_name':user['name']
    }


@app.get('/api/report')
def report(request: Request, month: Optional[str]=None):
    u = session_user(request)
    return generate_report(u,month_key(month))


@app.get('/api/report.pdf')
def report_pdf(request: Request, month: Optional[str]=None):
    u = session_user(request)
    r = generate_report(u,month_key(month))
    out = io.BytesIO()
    doc = SimpleDocTemplate(out, pagesize=A4, topMargin=38, bottomMargin=38)
    styles = getSampleStyleSheet()
    content = [Paragraph('MBA360 | Monthly Development Report',styles['Title']),Spacer(1,12),
               Paragraph(f"Student: {escape(r['user_name'])} &nbsp;&nbsp; Period: {r['month']}",styles['Normal']),Spacer(1,16)]
    rows = [['Learning activities',str(r['activities'])],['Learning hours',str(r['hours'])],
            ['Skills recorded this month',str(r['skills_count'])],['Wellness check-ins',str(r['wellness_entries'])],
            ['Average sleep',str(r['average_sleep'])+' h' if r['average_sleep'] is not None else 'Not logged'],
            ['Exercise logged',f"{r['exercise_minutes']} min"],
            ['Completed actions (current)',f"{r['actions_completed']} / {r['actions_total']}"]]
    table=Table(rows,colWidths=[240,230])
    table.setStyle(TableStyle([('ROWBACKGROUNDS',(0,0),(-1,-1),[colors.HexColor('#f0f5fa'),colors.white]),
      ('BOTTOMPADDING',(0,0),(-1,-1),9),('TOPPADDING',(0,0),(-1,-1),9)]))
    content += [
        table, Spacer(1, 18), Paragraph('Current career path', styles['Heading2']),
        Paragraph(escape(r['career']), styles['Normal']),
        Paragraph('Learning activities by focus area', styles['Heading2']),
    ]
    for area, count in r['by_area'].items():
        content.append(Paragraph(f'{escape(area)}: {count}', styles['Normal']))
    content += [
        Paragraph('Career skill evidence through the selected month', styles['Heading2']),
        Paragraph(escape('Recorded: ' + (', '.join(r['matched_skills']) or 'None logged')), styles['Normal']),
        Paragraph(escape('Still to document: ' + (', '.join(r['gaps']) or 'None')), styles['Normal']),
        Spacer(1, 12), Paragraph('Progress is based on student-entered activity.', styles['Italic']),
    ]
    doc.build(content)
    out.seek(0)
    return StreamingResponse(out,media_type='application/pdf',headers={'Content-Disposition':f'attachment; filename="MBA360_Report_{r["month"]}.pdf"'})


@app.get('/api/export.csv')
def export_csv(request: Request):
    u=session_user(request)
    with db() as c:
        rows=c.execute('SELECT activity_date,kind,title,area,skills,hours,notes FROM activities WHERE user_id=? ORDER BY activity_date DESC',(u['id'],)).fetchall()
    output=io.StringIO()
    writer=csv.writer(output)
    writer.writerow(['Date','Type','Title','Area','Skills','Hours','Notes'])
    for row in rows:
        values = dict(row)
        values['area'] = LEGACY_AREAS.get(row['area'], row['area'])
        # Excel formula-injection protection
        writer.writerow(["'"+str(v) if str(v).startswith(('=','+','-','@')) else v for v in values.values()])
    return Response(content=output.getvalue(),media_type='text/csv',headers={'Content-Disposition':'attachment; filename="MBA360_Activities.csv"'})


@app.get('/')
def index():
    return FileResponse(BASE/'static'/'index.html')


@app.get('/styles.css')
def stylesheet():
    return FileResponse(BASE/'static'/'styles.css',media_type='text/css')


@app.get('/app.js')
def script():
    return FileResponse(BASE/'static'/'app.js',media_type='application/javascript')
