"""MBA360° — student development MIS MVP. Python 3.10+."""
from __future__ import annotations
import csv
import hashlib
import hmac
import io
import os
import secrets
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import gettempdir
from typing import Optional

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from xml.sax.saxutils import escape

BASE = Path(__file__).resolve().parent
DEFAULT_DB_DIR = Path(gettempdir()) if os.getenv('VERCEL') == '1' else BASE
DB_PATH = Path(os.getenv('MBA360_DB_PATH', str(DEFAULT_DB_DIR / 'mba360.sqlite3')))
app = FastAPI(title='MBA360 API', version='1.0')
CAREER_SKILLS = {
    'Finance': ['Financial modelling', 'Valuation', 'Excel', 'Financial accounting', 'Power BI', 'Business analysis'],
    'Consulting': ['Problem solving', 'Excel', 'PowerPoint', 'Market research', 'Case interviews', 'Stakeholder communication'],
    'Marketing': ['Market research', 'Digital marketing', 'SEO', 'Brand strategy', 'Data analysis', 'Campaign planning'],
    'Analytics': ['Excel', 'SQL', 'Python', 'Power BI', 'Statistics', 'Data storytelling'],
    'Operations': ['Process improvement', 'Excel', 'Supply chain', 'Project management', 'Lean thinking', 'Data analysis'],
    'General Management': ['Leadership', 'Strategy', 'Communication', 'Excel', 'Project management', 'Financial literacy'],
}


@contextmanager
def db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(DB_PATH, timeout=15)) as conn:
        conn.row_factory = sqlite3.Row
        conn.execute('PRAGMA foreign_keys=ON')
        conn.execute('PRAGMA journal_mode=WAL')
        with conn:
            yield conn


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
        user = c.execute('''SELECT u.id,u.name,u.email,u.career,u.goal FROM sessions s
            JOIN users u ON u.id=s.user_id WHERE s.token_hash=? AND s.expires_at>?''',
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
    return session_user(request)


@app.put('/api/profile')
def profile(data: Profile, request: Request):
    safe_write_request(request)
    u = session_user(request)
    if data.career not in CAREER_SKILLS:
        raise HTTPException(422, 'Invalid career track')
    with db() as c:
        c.execute('UPDATE users SET name=?,career=?,goal=? WHERE id=?', (data.name.strip(), data.career, data.goal.strip(), u['id']))
    return {'ok': True}


@app.get('/api/activities')
def activities(request: Request):
    u = session_user(request)
    with db() as c:
        records = c.execute('SELECT * FROM activities WHERE user_id=? ORDER BY activity_date DESC,id DESC', (u['id'],)).fetchall()
    return [dict(x) for x in records]


@app.post('/api/activities')
def add_activity(data: Activity, request: Request):
    safe_write_request(request)
    u = session_user(request)
    if data.kind not in ['Course','Certification','Project','Workshop','Competition','Other'] or data.area not in ['Finance','Consulting','Marketing','Analytics','Operations','Leadership','General']:
        raise HTTPException(422, 'Invalid activity category')
    with db() as c:
        cur = c.execute('''INSERT INTO activities(user_id,title,kind,area,skills,hours,activity_date,notes)
            VALUES(?,?,?,?,?,?,?,?)''', (u['id'], data.title.strip(), data.kind, data.area, data.skills.strip(), data.hours, valid_date(data.activity_date), data.notes.strip()))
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
        datetime.strptime(month,'%Y-%m')
    except ValueError:
        raise HTTPException(422,'Invalid month')
    return month


def generate_report(user, month):
    with db() as c:
        aa = [dict(r) for r in c.execute('SELECT * FROM activities WHERE user_id=? AND substr(activity_date,1,7)=? ORDER BY activity_date DESC',(user['id'],month))]
        ww = [dict(r) for r in c.execute('SELECT * FROM wellness WHERE user_id=? AND substr(entry_date,1,7)=? ORDER BY entry_date DESC',(user['id'],month))]
        all_activities = [dict(r) for r in c.execute('SELECT * FROM activities WHERE user_id=?',(user['id'],))]
        actions = [dict(r) for r in c.execute('SELECT * FROM actions WHERE user_id=?',(user['id'],))]
    skills = sorted({skill.strip().lower() for a in all_activities for skill in a['skills'].split(',') if skill.strip()})
    required = CAREER_SKILLS.get(user['career'],CAREER_SKILLS['Consulting'])
    gaps = [s for s in required if s.lower() not in skills]
    recommendations = []
    for s in gaps[:3]:
        recommendations.append(f'Build evidence of {s} through a course, project or practice session.')
    if not aa:
        recommendations.append('Log at least one learning activity this month to establish a progress baseline.')
    if len(ww) < 4:
        recommendations.append('Try a weekly wellness check-in to understand your routine.')
    elif sum(x['sleep'] for x in ww)/len(ww) < 7:
        recommendations.append('Consider a more consistent sleep routine; aim for adequate rest.')
    if not recommendations:
        recommendations.append('Keep building your portfolio and review next month’s growth goals.')
    by_area = {area:len([a for a in aa if a['area']==area]) for area in ['Finance','Consulting','Marketing','Analytics','Operations','Leadership','General']}
    return {
        'month':month,'activities':len(aa),'hours':round(sum(x['hours'] for x in aa),1),
        'skills':skills,'skills_count':len(skills),'career':user['career'],'goal':user['goal'],
        'gaps':gaps,'matched_skills':[s for s in required if s.lower() in skills],
        'required_skills':required,'recommendations':recommendations,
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
            ['Unique logged skills',str(r['skills_count'])],['Wellness check-ins',str(r['wellness_entries'])],
            ['Average sleep',str(r['average_sleep'])+' h' if r['average_sleep'] is not None else 'Not logged'],
            ['Completed actions',f"{r['actions_completed']} / {r['actions_total']}"]]
    table=Table(rows,colWidths=[240,230])
    table.setStyle(TableStyle([('ROWBACKGROUNDS',(0,0),(-1,-1),[colors.HexColor('#f0f5fa'),colors.white]),
      ('BOTTOMPADDING',(0,0),(-1,-1),9),('TOPPADDING',(0,0),(-1,-1),9)]))
    content += [table,Spacer(1,18),Paragraph('Career direction',styles['Heading2']),
                Paragraph(escape(r['career']+' — '+(r['goal'] or 'No specific goal set')),styles['Normal']),
                Spacer(1,10),Paragraph('Potential skill gaps',styles['Heading2']),
                Paragraph(escape(', '.join(r['gaps']) or 'No gaps identified from the selected skill framework.'),styles['Normal']),
                Spacer(1,10),Paragraph('Next-month recommendations',styles['Heading2'])]
    for i,rec in enumerate(r['recommendations'],1):
        content.append(Paragraph(f'{i}. {escape(rec)}',styles['Normal']))
        content.append(Spacer(1,7))
    content += [Spacer(1,15),Paragraph('This report uses student-entered information and rule-based guidance, not clinical or placement predictions.',styles['Italic'])]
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
        # Excel formula-injection protection
        writer.writerow(["'"+str(v) if str(v).startswith(('=','+','-','@')) else v for v in row])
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
