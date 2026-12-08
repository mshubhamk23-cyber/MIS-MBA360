'use strict';
const app=document.getElementById('app');
const now = new Date();
const today = [now.getFullYear(), now.getMonth() + 1, now.getDate()]
    .map(part => String(part).padStart(2, '0')).join('-');
const currentMonth=today.slice(0,7);
const areas=['Finance','Consulting','Marketing','Analytics','Operations','Leadership','General'];
const careers=['Consulting','Finance','Marketing','Analytics','Operations','General Management'];
const kinds=['Course','Certification','Project','Workshop','Competition','Other'];
const icons={Overview:'▦',Learning:'▤',Career:'◎',Wellness:'♡',Reports:'▥',Settings:'⚙'};
let state={user:null,page:'Overview',activities:[],wellness:[],actions:[],report:null,month:currentMonth,authMode:'login',error:''};
const esc=(x)=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fmt=(date)=>{if(!date)return ''; const [y,m,d]=date.split('-');return `${d} ${['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][Number(m)-1]||m} ${y}`};
const months=(s)=>{const [y,m]=s.split('-');return new Date(Number(y),Number(m)-1).toLocaleString('en-IN',{month:'long',year:'numeric'})};
const opts=(values,selected)=>values.map(x=>`<option value="${esc(x)}" ${x===selected?'selected':''}>${esc(x)}</option>`).join('');
const pct=(n,d)=>d?Math.max(0,Math.min(100,Math.round(n/d*100))):0;
let toastTimer;

function toast(message) {
    const notice = document.getElementById('notice');
    clearTimeout(toastTimer);
    notice.textContent = message;
    toastTimer = setTimeout(() => { notice.textContent = ''; }, 4500);
}

async function api(path, options = {}) {
    let response;
    try {
        response = await fetch('/api' + path, {
            credentials: 'same-origin',
            headers: options.body ? {'Content-Type': 'application/json'} : {},
            ...options,
        });
    } catch {
        throw new Error('Unable to reach MBA360. Check your connection and try again.');
    }
    const data = await response.json().catch(() => null);
    if (response.ok && data !== null) return data;

    let detail = data?.detail;
    if (Array.isArray(detail)) {
        detail = detail.map(error => {
            const field = String(error.loc.at(-1) ?? 'Field').replaceAll('_', ' ');
            return `${field}: ${error.msg.replace(/^Value error, /, '')}`;
        }).join('. ');
    }
    const error = new Error(typeof detail === 'string' ? detail : 'MBA360 could not complete the request. Try again.');
    error.status = response.status;
    throw error;
}

function getReport(month) {
    return api('/report?month=' + encodeURIComponent(month));
}

async function refresh(user) {
    const [profile, activities, wellness, actions, report] = await Promise.all([
        user ?? api('/me'), api('/activities'), api('/wellness'), api('/actions'), getReport(state.month),
    ]);
    Object.assign(state, {user: profile, activities, wellness, actions, report});
    render();
}
function render(){app.innerHTML=state.user?layout():auth();bindCommon()}
function auth(){let register=state.authMode==='register';return `<div class="auth-page"><section class="auth-art"><div class="brand">MBA360<i>°</i><small>YOUR GROWTH OS</small></div><div><div class="eyebrow" style="color:#67d8c6">THE MBA JOURNEY, CONNECTED</div><h1>Your MBA.<br>Your growth.<br>Your future.</h1><p>Make progress visible. Organize your learning, build career readiness, and take care of your well-being — all in one place.</p></div><div class="glass"><div style="font-weight:700;margin-bottom:14px">Your progress, one view.</div><div class="bars"><b></b><b></b><b></b><b></b></div><div style="font-size:11px;color:#d5e4fc;margin-top:12px">LEARN &nbsp; • &nbsp; PREPARE &nbsp; • &nbsp; THRIVE</div></div></section><section class="auth-form-area"><form class="auth-form" id="auth-form"><div class="eyebrow">WELCOME TO MBA360°</div><h2>${register?'Create your account':'Welcome back'}</h2><p class="muted">${register?'Begin building your personal MBA development record.':'Sign in to continue your personal growth journey.'}</p>${register?field('Full name','name','text','Your name',true):''}${field('Email address','email','email','you@example.com',true)}${field('Password','password','password',register?'Minimum 8 characters':'Enter your password',true)}<div class="error" role="alert" ${state.error?'':'hidden'}>${esc(state.error)}</div><button class="btn" type="submit">${register?'Create account →':'Sign in →'}</button><p class="auth-alt">${register?'Already have an account?':'New to MBA360°?'} <button type="button" class="text-btn" data-auth-toggle>${register?'Sign in':'Create an account'}</button></p><p class="hint" style="text-align:center">Wellness check-ins are optional.</p></form></section></div>`}
function field(label,name,type='text',placeholder='',required=false,value=''){return `<div class="field"><label for="${name}">${label}</label><input id="${name}" name="${name}" type="${type}" placeholder="${esc(placeholder)}" ${required?'required':''} value="${esc(value)}" ${type==='password'?'minlength="8"':''}></div>`}
function nav(page){return `<button class="nav-item ${state.page===page?'active':''}" data-page="${page}" ${state.page===page?'aria-current="page"':''}><span aria-hidden="true" style="font-size:20px;width:20px;text-align:center">${icons[page]}</span>${page}</button>`}
function layout(){return `<div class="layout"><aside class="sidebar" id="sidebar"><div class="brand">MBA360<i>°</i><small>YOUR GROWTH OS</small></div><div class="side-caption">WORKSPACE</div>${['Overview','Learning','Career','Wellness','Reports'].map(nav).join('')}<div class="side-caption">ACCOUNT</div>${nav('Settings')}<div class="sidebar-bottom"><div class="mini-person"><span class="avatar">${esc((state.user.name||'S')[0].toUpperCase())}</span><div><strong>${esc(state.user.name)}</strong><small>${esc(state.user.career)} track</small></div></div><button class="logout" id="logout">↪ &nbsp; Sign out</button></div></aside><main class="main"><header class="topbar"><div style="display:flex;align-items:center;gap:13px"><button class="mobile-menu" id="menu" type="button" aria-label="Toggle navigation" aria-controls="sidebar" aria-expanded="false">☰</button><div><strong>MBA360° / ${esc(state.page)}</strong><p>Student development workspace</p></div></div><div class="topbar-right"><span class="tag">● &nbsp; MY GROWTH JOURNEY</span><span class="avatar">${esc((state.user.name||'S')[0].toUpperCase())}</span></div></header><section class="content">${pageContent()}<div class="footer">MBA360° &nbsp;•&nbsp; Learn. Prepare. Thrive. &nbsp;•&nbsp; Rule-based guidance, not clinical or placement advice.</div></section></main></div>`}
function heading(title,description,right=''){return `<div class="page-title"><div><div class="eyebrow">YOUR MBA JOURNEY</div><h1>${title}</h1><p>${description}</p></div>${right}</div>`}
function pageContent(){return ({Overview:overview,Learning:learning,Career:career,Wellness:wellness,Reports:reports,Settings:settings})[state.page]()}
function stat(label,value,foot,icon){return `<div class="panel stat"><div class="stat-icon">${icon}</div><span class="stat-label">${label}</span><strong>${esc(value)}</strong><span class="stat-foot">${foot}</span></div>`}
function bars(){const data=state.report.by_area;const maxima=Math.max(3,...Object.values(data));return Object.entries(data).filter(([k,v])=>v>0).sort((a,b)=>b[1]-a[1]).slice(0,5).map(([label,n])=>`<div class="progress-row"><div class="heading"><span>${label}</span><span>${n} activities</span></div><div class="progress-track"><div class="progress-bar" style="width:${pct(n,maxima)}%"></div></div></div>`).join('')||'<div class="empty">Add a learning activity to see your focus areas.</div>'}
function overview(){const r=state.report;return `${heading('Your growth, in focus.',`Here's your ${months(state.month)} student development snapshot.`,`<button class="btn secondary small" data-page="Reports">View report ↗</button>`)}<div class="hero"><div><span class="pill">✦ &nbsp; THE MBA360° EXPERIENCE</span><h2>Hello, ${esc(state.user.name.split(' ')[0])} 👋</h2><p>Every course, project and healthy habit is a step forward. Keep your momentum going and let your progress guide your next move.</p></div><div class="hero-icon">◉</div></div><div class="grid cols-4" style="margin-bottom:20px">${stat('Learning activities',r.activities,'Logged this month','▤')}${stat('Skills recorded',r.skills_count,'Unique skills from your logs','✦')}${stat('Career actions',r.actions_completed+'/'+r.actions_total,'Completed / total actions','◎')}${stat('Wellness check-ins',r.wellness_entries,'Logged this month','♡')}</div><div class="grid cols-2" style="margin-bottom:20px"><div class="panel"><h3 class="panel-title">Learning progress by focus area</h3><p class="panel-sub">Where you invested your time this month</p>${bars()}</div><div class="panel"><h3 class="panel-title">Your next best actions</h3><p class="panel-sub">Suggestions based on your goals and logged activity</p>${r.recommendations.slice(0,4).map((x,i)=>`<div class="action-line"><span class="dot">${i+1}</span><div><strong>${esc(x)}</strong></div></div>`).join('')}<button class="btn secondary small" style="margin-top:13px" data-page="Career">Open career roadmap →</button></div></div><div class="grid cols-2"><div class="panel"><h3 class="panel-title">Recent learning activities</h3><p class="panel-sub">Your latest entries this month</p>${r.recent_activities.length?r.recent_activities.slice(0,4).map(x=>`<div class="action-line"><span class="dot">▤</span><div><strong>${esc(x.title)}</strong><small>${esc(x.kind)} · ${fmt(x.activity_date)}</small></div></div>`).join(''):'<div class="empty">Your learning story begins with your first entry.</div>'}</div><div class="panel"><h3 class="panel-title">Well-being pulse</h3><p class="panel-sub">A simple check-in on sustainable growth</p><div class="grid cols-2"><div><div class="muted" style="font-size:12px">Average sleep</div><div style="font:800 30px Manrope;margin:10px 0">${r.average_sleep??'—'}<span style="font-size:15px">${r.average_sleep!==null?' hrs':''}</span></div></div><div><div class="muted" style="font-size:12px">Exercise logged</div><div style="font:800 30px Manrope;margin:10px 0">${r.exercise_minutes}<span style="font-size:15px"> min</span></div></div></div><div class="insight" style="margin-top:15px">Your well-being matters alongside your academic and career progress. ${r.wellness_entries?'Review your routine and keep checking in.':'Start with a quick wellness entry.'}</div></div></div>`}
function learning(){return `${heading('Learning log','Track your courses, projects, certifications and evidence of skills.',`<a class="btn secondary small" href="/api/export.csv">↓ Export CSV</a>`)}<div class="grid cols-2" style="align-items:start"><div class="panel"><h3 class="panel-title">Log a learning activity</h3><p class="panel-sub">What have you learned or accomplished?</p><form id="activity-form"><div class="field"><label for="title">Activity title</label><input name="title" id="title" placeholder="e.g. Financial modelling workshop" required maxlength="160"></div><div class="form-grid"><div class="field"><label for="kind">Activity type</label><select name="kind" id="kind">${opts(kinds,'Course')}</select></div><div class="field"><label for="area">Focus area</label><select name="area" id="area">${opts(areas,'Finance')}</select></div><div class="field"><label for="activity_date">Date completed</label><input type="date" name="activity_date" id="activity_date" value="${today}" required></div><div class="field"><label for="hours">Hours spent</label><input type="number" name="hours" id="hours" min="0" max="1000" step="0.5" value="2"></div></div><div class="field"><label for="skills">Skills developed <span class="muted">(comma-separated)</span></label><input name="skills" id="skills" maxlength="400" placeholder="Excel, Financial modelling"></div><div class="field"><label for="notes">Notes (optional)</label><textarea name="notes" id="notes" maxlength="1000" placeholder="What did you learn or produce?"></textarea></div><div class="form-actions"><button class="btn" type="submit">＋ Save activity</button></div></form></div><div class="panel"><h3 class="panel-title">Your learning profile</h3><p class="panel-sub">Skills gathered across all logged activities</p><div class="skill-list">${uniqueSkills().length?uniqueSkills().map(s=>`<span class="skill-pill done">✓ ${esc(s)}</span>`).join(''):'<div class="empty" style="width:100%">Skills will appear as you log learning activities.</div>'}</div><div class="insight" style="margin-top:24px"><strong>Tip:</strong> Use consistent skill names (e.g. "Excel", "Power BI", "SQL") so MBA360° can match them with your career track.</div></div></div><div class="panel" style="margin-top:20px"><h3 class="panel-title">Activity history</h3><p class="panel-sub">${state.activities.length} records saved to your private learning log</p>${state.activities.length?`<div class="table-wrap"><table class="data-table"><thead><tr><th>Activity</th><th>Type</th><th>Focus area</th><th>Date</th><th>Hours</th><th></th></tr></thead><tbody>${state.activities.map(x=>`<tr><td><strong>${esc(x.title)}</strong><div class="muted" style="margin-top:5px">${esc(x.skills||'No skills specified')}</div></td><td><span class="chip">${esc(x.kind)}</span></td><td>${esc(x.area)}</td><td>${fmt(x.activity_date)}</td><td>${x.hours}h</td><td><button class="icon-btn" aria-label="Delete activity" data-delete-activity="${x.id}">×</button></td></tr>`).join('')}</tbody></table></div>`:'<div class="empty">No activities yet. Add your first entry above.</div>'}</div>`}
function uniqueSkills(){const found=new Map();for(const a of state.activities)for(const x of a.skills.split(',')){const skill=x.trim();if(skill&&!found.has(skill.toLowerCase()))found.set(skill.toLowerCase(),skill)}return [...found.values()].sort()}
function career(){const r=state.report;return `${heading('Career roadmap','Turn your learning record into a focused career development plan.') }<div class="career-banner"><span class="eyebrow" style="color:#8ddfda">YOUR SELECTED CAREER PATH</span><h2>${esc(state.user.career)}</h2><p>${esc(state.user.goal||'Add a career goal under Settings to sharpen your development plan.')}</p></div><div class="grid cols-2" style="margin-bottom:20px"><div class="panel"><h3 class="panel-title">Skill readiness snapshot</h3><p class="panel-sub">An illustrative track-specific checklist, based on self-reported activities</p><div class="gauge"><div class="gauge-head"><span>Recorded target skills</span><span>${r.matched_skills.length} of ${r.required_skills.length}</span></div><div class="gauge-line"><div style="width:${pct(r.matched_skills.length,r.required_skills.length)}%"></div></div></div><div class="skill-list">${r.required_skills.map(s=>`<span class="skill-pill ${r.matched_skills.includes(s)?'done':''}">${r.matched_skills.includes(s)?'✓':'○'} ${esc(s)}</span>`).join('')}</div><div class="insight" style="margin-top:22px">A missing skill means it has not been logged in your profile; it does not necessarily mean you lack it.</div></div><div class="panel"><h3 class="panel-title">Recommended next steps</h3><p class="panel-sub">Rule-based guidance derived from your selected career track</p>${r.recommendations.map((x,i)=>`<div class="action-line"><span class="dot">${i+1}</span><div style="flex:1"><strong>${esc(x)}</strong></div><button class="btn secondary small" data-plan="${esc(x)}">＋ Plan</button></div>`).join('')}</div></div><div class="panel"><h3 class="panel-title">My action plan</h3><p class="panel-sub">Turn recommendations into tasks and mark progress as you go</p><form id="action-form" style="display:flex;gap:10px;margin-bottom:18px"><input class="input" name="title" aria-label="Action title" required maxlength="180" placeholder="Add an action, e.g. Complete Power BI case project"><button class="btn" type="submit" style="white-space:nowrap">＋ Add</button></form>${state.actions.length?state.actions.map(x=>`<div class="todo ${x.completed?'done':''}"><label class="todo-left"><input type="checkbox" data-toggle-action="${x.id}" ${x.completed?'checked':''}><span class="todo-title">${esc(x.title)}</span></label><button class="icon-btn" aria-label="Delete action" data-delete-action="${x.id}">×</button></div>`).join(''):'<div class="empty">No tasks planned yet. Add one above or choose a recommended next step.</div>'}</div>`}
function wellness(){const r=state.report;let recent=state.wellness.slice(0,7).reverse();return `${heading('Well-being tracker','Build sustainable routines alongside academic and career progress.') }<div class="grid cols-4" style="margin-bottom:20px">${stat('Check-ins',r.wellness_entries,'This month','♡')}${stat('Average sleep',r.average_sleep===null?'—':r.average_sleep+'h','Hours per night logged','☾')}${stat('Average stress',r.average_stress??'—','Scale: 1 low to 5 high','◌')}${stat('Exercise',r.exercise_minutes+'m','Minutes logged this month','↗')}</div><div class="grid cols-2" style="align-items:start"><div class="panel"><h3 class="panel-title">Daily wellness check-in</h3><p class="panel-sub">One check-in per date. Saving again updates that date.</p><form id="wellness-form"><div class="field"><label for="entry_date">Check-in date</label><input type="date" name="entry_date" id="entry_date" value="${today}" required></div><div class="form-grid"><div class="field"><label for="sleep">Sleep hours</label><input type="number" name="sleep" id="sleep" min="0" max="24" step="0.5" value="7" required></div><div class="field"><label for="exercise">Exercise (minutes)</label><input type="number" name="exercise" id="exercise" min="0" max="600" value="30" required></div><div class="field"><label for="stress">Stress level (1 low–5 high)</label><select name="stress" id="stress">${opts(['1','2','3','4','5'],'3')}</select></div><div class="field"><label for="mood">Mood (1 low–5 high)</label><select name="mood" id="mood">${opts(['1','2','3','4','5'],'4')}</select></div></div><div class="field"><label for="notes">Personal note (optional)</label><textarea name="notes" id="notes" maxlength="1000" placeholder="Anything you want to reflect on..."></textarea></div><div class="form-actions"><button class="btn" type="submit">♡ Save check-in</button></div></form><div class="hint">Wellness data is voluntary and for personal reflection only. MBA360° does not provide medical diagnosis or treatment.</div></div><div class="section-stack"><div class="panel"><h3 class="panel-title">Recent sleep patterns</h3><p class="panel-sub">Last seven recorded check-ins (not a clinical measure)</p>${recent.length?`<div class="wellness-visual">${recent.map(w=>`<div title="${fmt(w.entry_date)}: ${w.sleep} hours" style="height:${Math.min(100,w.sleep/10*100)}%"></div>`).join('')}</div><div class="muted" style="font-size:11px">${recent.map(x=>fmt(x.entry_date).slice(0,6)).join(' · ')}</div>`:'<div class="empty">Your trends will appear after your first check-in.</div>'}</div><div class="panel"><h3 class="panel-title">Check-in history</h3>${state.wellness.length?state.wellness.slice(0,8).map(w=>`<div class="action-line"><span class="dot">♡</span><div style="flex:1"><strong>${fmt(w.entry_date)}</strong><small>${w.sleep}h sleep · ${w.exercise}m exercise · stress ${w.stress}/5</small></div><button class="icon-btn" aria-label="Delete check-in" data-delete-wellness="${w.id}">×</button></div>`).join(''):'<div class="empty">No wellness check-ins yet.</div>'}</div></div></div>`}
function reports(){const r=state.report;return `${heading('Monthly reports','Reflect on progress and generate a downloadable personal development summary.',`<a class="btn" href="/api/report.pdf?month=${encodeURIComponent(state.month)}">↓ Download PDF</a>`)}<div class="panel no-print" style="margin-bottom:20px;display:flex;gap:14px;align-items:center"><label for="month-select" style="font-weight:700">Reporting month</label><input style="max-width:190px" class="input" type="month" id="month-select" value="${esc(state.month)}"><span class="muted" style="font-size:12px">Change the month to review historical activity</span></div><div class="report-hero"><div class="eyebrow">MBA360° / MONTHLY DEVELOPMENT REPORT</div><h2>${months(state.month)} growth review</h2><p>Prepared for ${esc(state.user.name)} · ${esc(state.user.career)} pathway</p><div class="report-metrics"><div><strong>${r.activities}</strong><span>LEARNING ACTIVITIES</span></div><div><strong>${r.hours}</strong><span>LEARNING HOURS</span></div><div><strong>${r.skills_count}</strong><span>SKILLS RECORDED</span></div><div><strong>${r.wellness_entries}</strong><span>WELLNESS CHECK-INS</span></div></div></div><div class="grid cols-2" style="margin-bottom:20px"><div class="panel"><h3 class="panel-title">Learning and career development</h3><p class="panel-sub">Focus areas and skill coverage</p>${bars()}<div style="margin-top:20px" class="insight"><strong>Current career direction:</strong> ${esc(state.user.career)}<br><strong>Skills evidenced:</strong> ${esc(r.matched_skills.join(', ')||'None logged yet')}<br><strong>Potential gaps:</strong> ${esc(r.gaps.join(', ')||'None from current skill list')}</div></div><div class="panel"><h3 class="panel-title">Balanced progress snapshot</h3><p class="panel-sub">Personal activity and wellness overview</p><div class="progress-row"><div class="heading"><span>Career actions completed</span><span>${r.actions_completed}/${r.actions_total}</span></div><div class="progress-track"><div class="progress-bar" style="width:${pct(r.actions_completed,r.actions_total)}%"></div></div></div><div class="progress-row"><div class="heading"><span>Wellness check-in days</span><span>${r.wellness_entries}</span></div><div class="progress-track"><div class="progress-bar" style="width:${pct(r.wellness_entries,8)}%"></div></div></div><div class="insight" style="margin-top:20px">Average sleep: <strong>${r.average_sleep===null?'Not recorded':r.average_sleep+' hours'}</strong><br>Exercise logged: <strong>${r.exercise_minutes} minutes</strong><br><span class="hint">Eight check-ins is a visual reference, not a wellness requirement.</span></div></div></div><div class="panel"><h3 class="panel-title">Your next-month action plan</h3><p class="panel-sub">Suggested focus areas based on the available data</p>${r.recommendations.map((x,i)=>`<div class="action-line"><span class="dot">${i+1}</span><div><strong>${esc(x)}</strong></div></div>`).join('')}<div class="insight" style="margin-top:18px">Recommendations are transparent, rule-based suggestions. They are not employment predictions or medical advice.</div></div>`}
function settings(){const u=state.user;return `${heading('Profile & preferences','Personalize your career track and development goals.')}<div class="grid cols-2"><div class="panel"><h3 class="panel-title">Student profile</h3><p class="panel-sub">Your selected career pathway shapes recommendations</p><form id="profile-form">${field('Full name','name','text','Full name',true,u.name)}<div class="field"><label for="profile-email">Email address</label><input id="profile-email" disabled value="${esc(u.email)}"></div><div class="field"><label for="career">Career interest</label><select name="career" id="career">${opts(careers,u.career)}</select></div><div class="field"><label for="goal">Career goal</label><textarea name="goal" id="goal" maxlength="400" placeholder="e.g. Prepare for corporate finance internships">${esc(u.goal)}</textarea></div><button type="submit" class="btn">Save profile</button></form></div><div class="panel"><h3 class="panel-title">Your data & privacy</h3><p class="panel-sub">Control the information stored in your account</p><div class="action-line"><span class="dot">🔒</span><div><strong>Private student records</strong><small>Each account can access only its own stored entries.</small></div></div><div class="action-line"><span class="dot">▤</span><div><strong>Download your activity log</strong><small>Export your learning data as a CSV file.</small></div></div><div class="action-line"><span class="dot">♡</span><div><strong>Voluntary wellness tracking</strong><small>Only log details you're comfortable recording.</small></div></div><a href="/api/export.csv" class="btn secondary small" style="margin-top:20px">↓ Export learning activities</a></div></div>`}
function formJson(form) {
    return Object.fromEntries(new FormData(form));
}

function showSignIn(message = '') {
    Object.assign(state, {
        user: null, page: 'Overview', activities: [], wellness: [], actions: [],
        report: null, month: currentMonth, authMode: 'login', error: message,
    });
    render();
}

let saving = false;

async function save(control, operation, message, onFailure) {
    if (saving) {
        onFailure?.();
        return;
    }
    saving = true;
    control.disabled = true;
    try {
        await operation();
    } catch (error) {
        if (error.status === 401) showSignIn(error.message);
        else {
            onFailure?.();
            toast(error.message);
        }
        saving = false;
        control.disabled = false;
        return;
    }
    try {
        await refresh();
        if (message) toast(message);
    } catch (error) {
        if (error.status === 401) showSignIn(error.message);
        else {
            control.closest('form')?.reset();
            toast('Change saved, but the view could not refresh. Reload the page to see it.');
        }
    } finally {
        saving = false;
        control.disabled = false;
    }
}

function bindForm(selector, path, method, message, numericFields = []) {
    document.querySelector(selector)?.addEventListener('submit', event => {
        event.preventDefault();
        const form = event.currentTarget;
        const data = formJson(form);
        for (const field of numericFields) data[field] = Number(data[field]);
        save(form.querySelector('[type="submit"]'),
            () => api(path, {method, body: JSON.stringify(data)}), message);
    });
}

function bindDelete(attribute, resource, prompt, message) {
    document.querySelectorAll('[' + attribute + ']').forEach(button => {
        button.addEventListener('click', () => {
            if (!confirm(prompt)) return;
            save(button, () => api(resource + '/' + button.getAttribute(attribute), {method: 'DELETE'}), message);
        });
    });
}

function bindAuth() {
    const form = document.querySelector('#auth-form');
    if (!form) return;
    const toggle = form.querySelector('[data-auth-toggle]');
    const notice = form.querySelector('[role="alert"]');
    form.addEventListener('submit', async event => {
        event.preventDefault();
        const submit = form.querySelector('[type="submit"]');
        submit.disabled = toggle.disabled = true;
        notice.hidden = true;
        try {
            const path = state.authMode === 'register' ? '/register' : '/login';
            await api(path, {method: 'POST', body: JSON.stringify(formJson(form))});
            await start();
        } catch (error) {
            notice.hidden = false;
            notice.textContent = error.message;
        } finally {
            submit.disabled = toggle.disabled = false;
        }
    });
    toggle.addEventListener('click', () => {
        state.authMode = state.authMode === 'login' ? 'register' : 'login';
        state.error = '';
        render();
        document.querySelector('#auth-form input')?.focus();
    });
}

function bindNavigation() {
    const menu = document.querySelector('#menu');
    if (!menu) return;
    const sidebar = document.querySelector('#sidebar');
    const setMenu = open => {
        sidebar.classList.toggle('show', open);
        menu.setAttribute('aria-expanded', String(open));
    };
    menu.addEventListener('click', () => {
        const open = !sidebar.classList.contains('show');
        setMenu(open);
        if (open) sidebar.querySelector('.nav-item.active')?.focus();
    });
    sidebar.addEventListener('keydown', event => {
        if (event.key !== 'Escape') return;
        setMenu(false);
        menu.focus();
    });
    document.querySelectorAll('[data-page]').forEach(button => {
        button.addEventListener('click', () => {
            state.page = button.dataset.page;
            render();
            const heading = app.querySelector('main h1');
            heading.tabIndex = -1;
            heading.focus({preventScroll: true});
            window.scrollTo(0, 0);
        });
    });
}

function bindCommon() {
    bindAuth();
    bindNavigation();
    document.querySelector('#logout')?.addEventListener('click', async event => {
        const button = event.currentTarget;
        if (saving) return;
        button.disabled = true;
        try {
            await api('/logout', {method: 'POST'});
            showSignIn();
        } catch (error) {
            toast(error.message);
        } finally {
            button.disabled = false;
        }
    });
    bindForm('#activity-form', '/activities', 'POST', 'Activity saved', ['hours']);
    bindForm('#wellness-form', '/wellness', 'POST', 'Check-in saved', ['sleep', 'exercise', 'stress', 'mood']);
    bindForm('#action-form', '/actions', 'POST', 'Action added');
    bindForm('#profile-form', '/profile', 'PUT', 'Profile saved');
    bindDelete('data-delete-activity', '/activities', 'Delete this activity?', 'Activity deleted');
    bindDelete('data-delete-wellness', '/wellness', 'Delete this check-in?', 'Check-in deleted');
    bindDelete('data-delete-action', '/actions', 'Delete this action?', 'Action deleted');

    document.querySelectorAll('[data-plan]').forEach(button => {
        button.addEventListener('click', () => save(button, () => api('/actions', {
            method: 'POST', body: JSON.stringify({title: button.dataset.plan}),
        }), 'Recommendation added to action plan'));
    });
    document.querySelectorAll('[data-toggle-action]').forEach(checkbox => {
        checkbox.addEventListener('change', () => {
            const checked = checkbox.checked;
            save(checkbox, () => api('/actions/' + checkbox.dataset.toggleAction, {
                method: 'PATCH', body: JSON.stringify({completed: checked}),
            }), '', () => { checkbox.checked = !checked; });
        });
    });
    document.querySelector('#month-select')?.addEventListener('change', async event => {
        const input = event.currentTarget;
        const month = input.value || currentMonth;
        input.value = state.month;
        if (saving) return;
        input.disabled = true;
        try {
            const report = await getReport(month);
            if (!input.isConnected) return;
            Object.assign(state, {month, report});
            render();
            document.querySelector('#month-select')?.focus();
        } catch (error) {
            if (error.status === 401) showSignIn(error.message);
            else toast(error.message);
        } finally {
            input.disabled = false;
        }
    });
}

async function start() {
    try {
        const user = await api('/me');
        await refresh(user);
    } catch (error) {
        if (error.status === 401) {
            showSignIn();
            return;
        }
        app.innerHTML = '<main class="loading-screen"><p role="alert">' + esc(error.message)
            + '</p><button class="btn" type="button">Try again</button></main>';
        app.querySelector('button').addEventListener('click', start, {once: true});
    }
}

start();
