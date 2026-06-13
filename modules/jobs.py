"""
RecruitFlow — Jobs Module
Handles: open positions CRUD + public apply/track endpoints
"""
import html, os, hashlib, json as _json
from flask import Blueprint, request
from database import query, mutate, ok, err, audit_log, get_job, get_dept_name, get_dept_id, insert_history, insert_notification
from modules.auth import require_auth, require_role, require_hr_or_manager, get_current_user, get_department_filter, can_user_manage_stage
from modules.notifications import send_email_notification
from modules.constants import ALLOWED_MIME, ALLOWED_EXT, MAX_FILE_SIZE, STAGES_ORDER
from datetime import datetime
import puremagic

UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'uploads')

jobs_bp = Blueprint('jobs', __name__)

# ── Jobs ───────────────────────────────────────────────────
@jobs_bp.route('/api/jobs', methods=['GET'])
def list_jobs():
    # Pagination parameters
    page = int(request.args.get('page', 1))
    per_page = min(int(request.args.get('per_page', 100)), 500)
    offset = (page - 1) * per_page

    dept_col, dept_val = get_department_filter()
    dept_join = ""
    dept_args = []
    if dept_val:
        dept_join = " AND j.department_id=?"
        dept_args = [dept_val]

    rows = query(f"""
        SELECT j.*, COUNT(c.id) applicants
        FROM jobs j
        LEFT JOIN candidates c ON c.job_title = j.title
        WHERE 1=1 {dept_join}
        GROUP BY j.id
        ORDER BY j.created_at DESC
        LIMIT ? OFFSET ?
    """, dept_args + [per_page, offset])

    total_result = query(f"SELECT COUNT(*) as total FROM jobs WHERE 1=1 {dept_join}", dept_args, one=True)
    total = total_result['total']

    return ok({
        'data': rows,
        'pagination': {
            'page': page,
            'per_page': per_page,
            'total': total,
            'pages': (total + per_page - 1) // per_page
        }
    })

@jobs_bp.route('/api/jobs/<int:jid>', methods=['GET'])
def get_job(jid):
    j = query("SELECT * FROM jobs WHERE id=?", (jid,), one=True)
    if not j: return err('Job not found', 404)
    return ok(j)

@jobs_bp.route('/api/jobs', methods=['POST'])
@require_role('admin', 'hr')
def add_job():
    d = request.json or {}
    if not d.get('title'): return err('title is required')
    u = get_current_user()
    dept_id = d.get('department_id')
    dept_name = ''
    if dept_id:
        dept = query("SELECT name FROM departments WHERE id=?", (dept_id,), one=True)
        dept_name = dept['name'] if dept else ''
    else:
        dept_name = d.get('department', '')
        if dept_name:
            dept = query("SELECT id FROM departments WHERE name=?", (dept_name,), one=True)
            dept_id = dept['id'] if dept else None
    hide = d.get('hide_fields', [])
    if isinstance(hide, list):
        hide = _json.dumps(hide)
    jid = mutate(
        """INSERT INTO jobs (title,department,department_id,type,technical,status,
           role_purpose,key_responsibilities,qualifications,location,
           experience_level,salary_range,vacancies,closing_date,hide_fields,
           min_english,min_experience,min_education,require_driving_license,location_pref)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (d['title'], dept_name, dept_id, d.get('type', 'Full-Time'),
         1 if d.get('technical') else 0, d.get('status', 'active'),
         d.get('role_purpose', ''), d.get('key_responsibilities', ''),
         d.get('qualifications', ''), d.get('location', ''),
         d.get('experience_level', ''), d.get('salary_range', ''),
         d.get('vacancies', 1), d.get('closing_date', ''), hide,
         d.get('min_english', ''), d.get('min_experience', 0),
         d.get('min_education', ''), 1 if d.get('require_driving_license') else 0,
         d.get('location_pref', ''))
    )
    audit_log(u['id'] if u else None, u['name'] if u else 'HR', 'create_job', 'job', jid,
              details=f"Title: {d['title']}, Dept: {dept_name}")
    return ok(query("SELECT * FROM jobs WHERE id=?", (jid,), one=True))

@jobs_bp.route('/api/jobs/<int:jid>', methods=['PUT'])
@require_role('admin', 'hr')
def update_job(jid):
    d = request.json or {}
    u = get_current_user()
    dept_id = d.get('department_id')
    dept_name = ''
    if dept_id:
        dept = query("SELECT name FROM departments WHERE id=?", (dept_id,), one=True)
        dept_name = dept['name'] if dept else ''
    elif 'department' in d:
        dept_name = d['department']
        dept = query("SELECT id FROM departments WHERE name=?", (dept_name,), one=True)
        dept_id = dept['id'] if dept else None
    else:
        existing = query("SELECT * FROM jobs WHERE id=?", (jid,), one=True)
        if existing:
            dept_id = existing.get('department_id')
            dept_name = existing.get('department', '')
    hide = d.get('hide_fields', [])
    if isinstance(hide, list):
        hide = _json.dumps(hide)
    existing_status = d.get('status') or (query("SELECT status FROM jobs WHERE id=?", (jid,), one=True) or {}).get('status', 'active')
    mutate(
        """UPDATE jobs SET title=?, department=?, department_id=?, type=?, technical=?, status=?,
           role_purpose=?, key_responsibilities=?, qualifications=?, location=?,
           experience_level=?, salary_range=?, vacancies=?, closing_date=?, hide_fields=?,
           min_english=?, min_experience=?, min_education=?, require_driving_license=?, location_pref=?
           WHERE id=?""",
        (d.get('title', ''), dept_name, dept_id, d.get('type'), 1 if d.get('technical') else 0,
         existing_status,
         d.get('role_purpose', ''), d.get('key_responsibilities', ''),
         d.get('qualifications', ''), d.get('location', ''),
         d.get('experience_level', ''), d.get('salary_range', ''),
         d.get('vacancies', 1), d.get('closing_date', ''), hide,
         d.get('min_english', ''), d.get('min_experience', 0),
         d.get('min_education', ''), 1 if d.get('require_driving_license') else 0,
         d.get('location_pref', ''), jid)
    )
    audit_log(u['id'] if u else None, u['name'] if u else 'HR', 'update_job', 'job', jid,
              details=f"Updated {d.get('title')}")
    return ok(query("SELECT * FROM jobs WHERE id=?", (jid,), one=True))

@jobs_bp.route('/api/jobs/<int:jid>', methods=['DELETE'])
@require_role('admin')
def delete_job(jid):
    u = get_current_user()
    j = query("SELECT title FROM jobs WHERE id=?", (jid,), one=True)
    audit_log(u['id'] if u else None, u['name'] if u else 'HR', 'delete_job', 'job', jid,
              details=f"Deleted {j['title'] if j else 'unknown'}")
    mutate("DELETE FROM jobs WHERE id=?", (jid,))
    return ok({'deleted': jid})

# ── Public: Apply ──────────────────────────────────────────
from extensions import csrf, limiter

@jobs_bp.route('/api/apply', methods=['POST'])
@csrf.exempt
@limiter.limit("5 per minute")
def apply():
    # Handle both JSON and multipart (with file upload)
    if request.content_type and 'multipart/form-data' in request.content_type:
        d = request.form.to_dict()
        cv_file = request.files.get('cv')
    else:
        d = request.json or {}
        cv_file = None

    if not d.get('name') or not d.get('email') or not d.get('job_title'):
        return err('name, email, and job_title are required')
    # check duplicate
    existing = query("SELECT id FROM candidates WHERE email=? AND job_title=?",
                     (d['email'], d['job_title']), one=True)
    if existing: return err('You have already applied for this position')
    # Look up job's department_id and screening requirements
    job_row = query("SELECT id, department_id, min_english, min_experience, min_education, require_driving_license, location_pref FROM jobs WHERE title=? LIMIT 1", (d['job_title'],), one=True)
    job_id = job_row['id'] if job_row else None
    dept_id = job_row['department_id'] if job_row else None
    # Save screening data
    english_level = d.get('english_level', '')
    experience_years = d.get('experience_years')
    if experience_years:
        try: experience_years = int(experience_years)
        except: experience_years = None
    education_level = d.get('education_level', '')
    driving_license = d.get('driving_license', 0)
    if isinstance(driving_license, str): driving_license = 1 if driving_license.lower() in ('true','yes','1','on') else 0

    cid = mutate(
        "INSERT INTO candidates (name,email,phone,job_title,job_id,department_id,stage,technical,notes,source,english_level,experience_years,education_level,driving_license) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (d['name'], d['email'], d.get('phone', ''), d['job_title'],
         job_id, dept_id,
         'applied', 1 if d.get('technical') else 0,
         d.get('cover', ''), d.get('source', 'Portal'),
         english_level, experience_years, education_level, driving_license)
    )

    # Handle CV upload
    cv_path = None
    if cv_file and cv_file.filename:
        ext = cv_file.filename.rsplit('.', 1)[1].lower() if '.' in cv_file.filename else ''
        if ext not in ALLOWED_EXT:
            return err(f'Extension .{ext} not allowed. Allowed: {", ".join(ALLOWED_EXT)}')
        file_bytes = cv_file.read()
        if len(file_bytes) > MAX_FILE_SIZE:
            return err(f'File exceeds {MAX_FILE_SIZE // 1024 // 1024}MB limit')
        try:
            mime = puremagic.from_string(file_bytes[:2048], mime=True)
            if mime not in ALLOWED_MIME:
                return err(f'File type ({mime}) not allowed')
        except Exception:
            return err('Could not verify file type')
        file_hash = hashlib.sha256(file_bytes).hexdigest()[:16]
        safe_name = f"{file_hash}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.{ext}"
        fpath = os.path.join(UPLOAD_FOLDER, safe_name)
        os.makedirs(UPLOAD_FOLDER, exist_ok=True)
        with open(fpath, 'wb') as out:
            out.write(file_bytes)
        cv_path = f'/uploads/{safe_name}'
        mutate("UPDATE candidates SET cv_filename=?, cv_path=? WHERE id=?",
               (cv_file.filename, cv_path, cid))

    # ── Auto-screening: compare answers against job requirements ──
    reject_reason = None
    if job_row:
        if job_row.get('min_english') and english_level:
            levels = ['Basic','Good','Fluent','Native']
            if english_level not in levels or levels.index(english_level) < levels.index(job_row['min_english']):
                reject_reason = f"English level requirement: {job_row['min_english']}"
        if not reject_reason and job_row.get('min_experience') and experience_years is not None:
            if experience_years < job_row['min_experience']:
                reject_reason = f"Minimum experience requirement: {job_row['min_experience']} years"
        if not reject_reason and job_row.get('min_education') and education_level:
            edu_levels = ['High School','Diploma','Bachelor','Master','PhD']
            if education_level not in edu_levels or edu_levels.index(education_level) < edu_levels.index(job_row['min_education']):
                reject_reason = f"Education requirement: {job_row['min_education']}"
        if not reject_reason and job_row.get('require_driving_license'):
            if not driving_license:
                reject_reason = "Driving license required"
        if not reject_reason and job_row.get('location_pref') and d.get('location_pref'):
            if d['location_pref'].lower() != job_row['location_pref'].lower():
                reject_reason = f"Location preference: {job_row['location_pref']}"

    if reject_reason:
        mutate("UPDATE candidates SET stage='rejected', auto_rejected=1, reject_reason=? WHERE id=?", (reject_reason, cid))
        mutate("INSERT INTO history (candidate_id,stage,note) VALUES (?,?,?)",
               (cid, 'rejected', f'Auto-rejected: {reject_reason}'))
        # Send generic rejection email
        reject_body = (f"Dear {html.escape(d['name'])},<br><br>"
                       f"Thank you for your interest in the <strong>{html.escape(d['job_title'])}</strong> position "
                       f"and for taking the time to submit your application.<br><br>"
                       f"After careful review, we regret to inform you that we have decided to move forward "
                       f"with other candidates whose qualifications more closely match the requirements "
                       f"of this role.<br><br>"
                       f"We appreciate your interest and wish you the best in your future endeavors.<br><br>"
                       f"Best regards,<br>HR Team")
        sent_rej, _ = send_email_notification(d['email'], d['name'],
                                              f"Update on Your Application — {d['job_title']}", reject_body)
        mutate("INSERT INTO notifications (candidate_id,channel,title,body,sent,email_sent) VALUES (?,?,?,?,?,?)",
               (cid, 'email', 'Application Status Update', reject_body, 1, 1 if sent_rej else 0))
        # Notify HR dashboard
        from database import get_db
        db = get_db()
        db.execute("INSERT INTO audit_log (action,entity_type,entity_id,details) VALUES (?,?,?,?)",
                   ('auto_rejected', 'candidate', cid, f"Candidate {d['name']} auto-rejected for {d['job_title']}: {reject_reason}"))
        db.commit()
        # Real-time socket notification for HR
        try:
            from extensions import socketio
            socketio.emit('candidate_updated', {
                'candidate_id': cid,
                'stage': 'rejected',
                'name': d['name'],
                'auto_rejected': True,
                'reason': reject_reason,
                'timestamp': datetime.utcnow().isoformat()
            }, room='hr_team')
        except Exception:
            pass
        return ok({'id': cid, 'auto_rejected': True, 'reason': reject_reason})

    ref = f"APP-{datetime.now().year}-{str(cid).zfill(3)}"
    mutate("INSERT INTO history (candidate_id,stage,note) VALUES (?,?,?)",
           (cid, 'applied', 'Application submitted via candidate portal'))
    mutate("UPDATE candidates SET stage=? WHERE id=?", ('screening', cid))
    mutate("INSERT INTO history (candidate_id,stage,note) VALUES (?,?,?)",
           (cid, 'screening', 'Application passed initial screening — moved to CV review'))
    # confirmation email
    body = (f"Dear {html.escape(d['name'])},<br><br>"
            f"Thank you for applying for <strong>{html.escape(d['job_title'])}</strong>.<br><br>"
            f"Your application has passed the initial screening and is now in <strong>CV Screening</strong> stage.<br><br>"
            f"<strong>Reference Number:</strong> {html.escape(ref)}<br><br>"
            f"Our HR team will review your CV and contact you for a <strong>phone interview within 3 working days</strong>.")
    sent, _ = send_email_notification(d['email'], d['name'],
                                      f"Application Passed Screening — {d['job_title']}", body)
    mutate("INSERT INTO notifications (candidate_id,channel,title,body,sent,email_sent) VALUES (?,?,?,?,?,?)",
           (cid, 'email', 'Application Passed Screening', body, 1, 1 if sent else 0))
    # Notify HR dashboard
    try:
        from extensions import socketio
        socketio.emit('candidate_updated', {
            'candidate_id': cid, 'stage': 'screening',
            'name': d['name'], 'timestamp': datetime.utcnow().isoformat()
        }, room='hr_team')
    except Exception:
        pass
    return ok({'id': cid, 'ref': ref, 'email_sent': sent, 'cv_uploaded': cv_path is not None})

# ── Public: Track application ──────────────────────────────
@jobs_bp.route('/api/track/<email>', methods=['GET'])
@limiter.limit("10 per minute")
def track(email):
    # Pagination parameters
    page = int(request.args.get('page', 1))
    per_page = min(int(request.args.get('per_page', 100)), 500)
    offset = (page - 1) * per_page

    # Get paginated applications for this email
    apps = query("SELECT * FROM candidates WHERE email=? ORDER BY created_at DESC LIMIT ? OFFSET ?",
                 (email, per_page, offset))
    # Fetch history for these candidates in one query
    if apps:
        candidate_ids = [a['id'] for a in apps]
        placeholders = ','.join(['?'] * len(candidate_ids))
        history_rows = query(f"SELECT * FROM history WHERE candidate_id IN ({placeholders}) ORDER BY created_at", candidate_ids)
        # Group history by candidate_id
        history_by_candidate = {}
        for h in history_rows:
            history_by_candidate.setdefault(h['candidate_id'], []).append(h)
        # Attach history to each application
        for a in apps:
            a['history'] = history_by_candidate.get(a['id'], [])
    else:
        history_by_candidate = {}

    # Get total count for pagination
    total_result = query("SELECT COUNT(*) as total FROM candidates WHERE email=?", (email,), one=True)
    total = total_result['total']

    return ok({
        'data': apps,
        'pagination': {
            'page': page,
            'per_page': per_page,
            'total': total,
            'pages': (total + per_page - 1) // per_page
        }
    })
