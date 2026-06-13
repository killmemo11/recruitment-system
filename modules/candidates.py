"""
RecruitFlow — Candidates Module
Handles: CRUD, stage moves, CV upload, scorecards, history
"""
import os, html
from datetime import datetime
from flask import Blueprint, request, session
from werkzeug.utils import secure_filename
from database import query, mutate, ok, err, audit_log, get_candidate, insert_history, insert_notification
from modules.auth import require_auth, require_role, require_hr_or_manager, get_current_user, get_department_filter, can_user_manage_stage
from modules.notifications import send_email_notification
from modules.constants import ALLOWED_MIME, ALLOWED_EXT, MAX_FILE_SIZE

candidates_bp = Blueprint('candidates', __name__)

UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'uploads')
import puremagic
import hashlib

def allowed_file(filename: str, file_bytes: bytes) -> tuple[bool, str]:
    """Check file type using actual content not just extension"""
    if '.' not in filename:
        return False, 'الملف لا يحتوي على امتداد'
    
    ext = filename.rsplit('.', 1)[1].lower()
    if ext not in ALLOWED_EXT:
        return False, f'الامتداد .{ext} غير مسموح به. المسموح: {", ".join(ALLOWED_EXT)}'
    
    try:
        mime = puremagic.from_string(file_bytes[:2048], mime=True)
        if mime not in ALLOWED_MIME:
            return False, f'نوع الملف الفعلي ({mime}) غير مسموح به'
    except Exception:
        return False, 'تعذّر التحقق من نوع الملف'
    
    return True, ''

# ── List / Search ──────────────────────────────────────────
@candidates_bp.route('/api/candidates', methods=['GET'])
@require_auth
def list_candidates():
    stage  = request.args.get('stage')
    search = request.args.get('q', '').strip()
    # Pagination parameters — default 100 so frontend gets all records in one shot
    page = int(request.args.get('page', 1))
    per_page = min(int(request.args.get('per_page', 100)), 500)
    offset = (page - 1) * per_page

    # Base query with subquery for last_note
    sql = """
        SELECT c.*,
               (SELECT note FROM history h
                WHERE h.candidate_id = c.id
                ORDER BY h.created_at DESC
                LIMIT 1) as last_note
        FROM candidates c
        WHERE 1=1
    """
    count_sql = "SELECT COUNT(*) as total FROM candidates WHERE 1=1"
    args = []
    count_args = []

    if stage and stage != 'all':
        sql += " AND c.stage=?"
        count_sql += " AND c.stage=?"
        args.append(stage)
        count_args.append(stage)
    if search:
        sql += " AND (c.name LIKE ? OR c.email LIKE ? OR c.job_title LIKE ?)"
        count_sql += " AND (c.name LIKE ? OR c.email LIKE ? OR c.job_title LIKE ?)"
        search_term = f'%{search}%'
        args += [search_term] * 3
        count_args += [search_term] * 3

    dept_col, dept_val = get_department_filter()
    if dept_val:
        sql += " AND c.department_id=?"
        count_sql += " AND c.department_id=?"
        args.append(dept_val)
        count_args.append(dept_val)

    sql += " ORDER BY c.created_at DESC LIMIT ? OFFSET ?"
    args.extend([per_page, offset])

    rows = query(sql, args)
    total_result = query(count_sql, count_args, one=True)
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

# ── Get single ─────────────────────────────────────────────
@candidates_bp.route('/api/candidates/<int:cid>', methods=['GET'])
@require_auth
def get_candidate(cid):
    c = query("SELECT * FROM candidates WHERE id=?", (cid,), one=True)
    if not c: return err('Candidate not found', 404)
    c['history']       = query("SELECT * FROM history WHERE candidate_id=? ORDER BY created_at", (cid,))
    c['notifications'] = query("SELECT * FROM notifications WHERE candidate_id=? ORDER BY created_at DESC", (cid,))
    c['scorecards']    = query("SELECT * FROM scorecards WHERE candidate_id=? ORDER BY created_at", (cid,))
    c['offers']        = query("SELECT * FROM offers WHERE candidate_id=? ORDER BY created_at DESC LIMIT 1", (cid,))
    return ok(c)

# ── Add ────────────────────────────────────────────────────
@candidates_bp.route('/api/candidates', methods=['POST'])
@require_role('admin', 'hr')
def add_candidate():
    d = request.json or {}
    if not d.get('name') or not d.get('email'):
        return err('name and email are required')
    u   = get_current_user()
    job_title = d.get('job_title', '')
    job_row = query("SELECT id, department_id FROM jobs WHERE title=? LIMIT 1", (job_title,), one=True) if job_title else None
    job_id = job_row['id'] if job_row else None
    dept_id = d.get('department_id') or (job_row['department_id'] if job_row else None)
    cid = mutate(
        "INSERT INTO candidates (name,email,phone,job_title,job_id,department_id,stage,technical,notes,source) VALUES (?,?,?,?,?,?,?,?,?,?)",
        (d['name'], d['email'], d.get('phone', ''), job_title,
         job_id, dept_id,
         d.get('stage', 'applied'), 1 if d.get('technical') else 0,
         d.get('notes', ''), d.get('source', 'Manual'))
    )
    mutate("INSERT INTO history (candidate_id,stage,note,created_by) VALUES (?,?,?,?)",
           (cid, d.get('stage', 'applied'), 'Candidate added manually', u['name'] if u else 'HR'))
    audit_log(u['id'] if u else None, u['name'] if u else 'HR', 'create_candidate', 'candidate', cid,
              details=f"Added {d['name']} for {d.get('job_title','')}")
    return ok(query("SELECT * FROM candidates WHERE id=?", (cid,), one=True))

# ── Update ─────────────────────────────────────────────────
@candidates_bp.route('/api/candidates/<int:cid>', methods=['PUT'])
@require_role('admin', 'hr')
def update_candidate(cid):
    d      = request.json or {}
    fields, args = [], []
    allowed = ['name', 'email', 'phone', 'job_title', 'job_id', 'department_id',
               'stage', 'notes', 'score_comm', 'score_tech', 'score_fit', 'test_done']
    for col in allowed:
        if col in d:
            fields.append(f"{col}=?")
            args.append(d[col])
    if not fields: return err('Nothing to update')
    args.append(cid)
    mutate(f"UPDATE candidates SET {', '.join(fields)} WHERE id=?", args)
    return ok(query("SELECT * FROM candidates WHERE id=?", (cid,), one=True))

# ── Delete ─────────────────────────────────────────────────
@candidates_bp.route('/api/candidates/<int:cid>', methods=['DELETE'])
@require_role('admin', 'hr')
def delete_candidate(cid):
    u = get_current_user()
    c = query("SELECT name, job_title FROM candidates WHERE id=?", (cid,), one=True)
    mutate("DELETE FROM candidates WHERE id=?", (cid,))
    audit_log(u['id'] if u else None, u['name'] if u else 'HR', 'delete_candidate', 'candidate', cid,
              details=f"Deleted {c['name'] if c else 'unknown'} ({c['job_title'] if c else 'N/A'})")
    return ok({'deleted': cid})

# ── Move stage ─────────────────────────────────────────────
@candidates_bp.route('/api/candidates/<int:cid>/move', methods=['POST'])
@require_hr_or_manager
def move_candidate(cid):
    d     = request.json or {}
    stage = d.get('stage')
    note  = d.get('note', f"Moved to {stage}")
    if not stage: return err('stage is required')
    u = get_current_user()
    # Check if manager can manage this stage
    if not can_user_manage_stage(stage):
        return err(f'You do not have permission to move candidates to "{stage}" stage')
    # If manager, ensure candidate is in their department
    dept_col, dept_val = get_department_filter()
    if dept_val:
        c = query("SELECT department_id FROM candidates WHERE id=?", (cid,), one=True)
        if not c or c['department_id'] != dept_val:
            return err('You can only manage candidates in your department')
    old_stage = query("SELECT stage FROM candidates WHERE id=?", (cid,), one=True)
    old_stage = old_stage['stage'] if old_stage else None
    mutate("UPDATE candidates SET stage=? WHERE id=?", (stage, cid))
    mutate("INSERT INTO history (candidate_id,stage,note,created_by) VALUES (?,?,?,?)",
           (cid, stage, note, u['name'] if u else 'HR'))
    
    audit_log(u['id'] if u else None, u['name'] if u else 'HR', 'move_candidate', 'candidate', cid,
              details=f"Stage: {old_stage} → {stage}")

    c = query("SELECT * FROM candidates WHERE id=?", (cid,), one=True)
    if c:
        # Emit WebSocket real-time update
        from extensions import socketio
        socketio.emit('candidate_updated', {
            'candidate_id': cid,
            'stage': stage,
            'name': c['name'],
            'timestamp': datetime.utcnow().isoformat()
        }, room='hr_team')

        # auto rejection email
        if stage == 'rejected':
            body = (f"Dear {html.escape(c['name'])},<br><br>Thank you for your interest in the "
                    f"<strong>{html.escape(c['job_title'])}</strong> position. After careful consideration, "
                    f"we have decided to move forward with other candidates.<br><br>"
                    f"We wish you the best in your career journey.")
            sent, _ = send_email_notification(c['email'], c['name'],
                                              f"Update on Your Application — {c['job_title']}", body)
            mutate("INSERT INTO notifications (candidate_id,channel,title,body,sent,email_sent) VALUES (?,?,?,?,?,?)",
                   (cid, 'email', 'Application Update', body, 1, 1 if sent else 0))
    return ok({'stage': stage})

# ── Attach CV (after upload) ───────────────────────────────
@candidates_bp.route('/api/candidates/<int:cid>/cv', methods=['POST'])
@require_role('admin', 'hr')
def attach_cv(cid):
    d = request.json or {}
    path = d.get('path', '')
    # Validate path: must start with /uploads/, no path traversal
    if not path.startswith('/uploads/'):
        return err('Invalid CV path: must be under /uploads/')
    if '/../' in path or '..' in path.split('/'):
        return err('Invalid CV path: path traversal detected')
    mutate("UPDATE candidates SET cv_filename=?, cv_path=? WHERE id=?",
           (d.get('filename'), path, cid))
    return ok({'cv_path': path})

# ── Upload CV file ─────────────────────────────────────────
@candidates_bp.route('/api/upload/cv', methods=['POST'])
@require_auth
def upload_cv():
    if 'file' not in request.files:
        return err('لم يتم إرسال ملف')
    
    f = request.files['file']
    if not f.filename:
        return err('اسم الملف فارغ')
    
    file_bytes = f.read()
    if len(file_bytes) > MAX_FILE_SIZE:
        return err(f'حجم الملف يتجاوز الحد المسموح ({MAX_FILE_SIZE // 1024 // 1024}MB)')
    
    is_valid, error_msg = allowed_file(f.filename, file_bytes)
    if not is_valid:
        return err(error_msg)
    
    file_hash = hashlib.sha256(file_bytes).hexdigest()[:16]
    ext = f.filename.rsplit('.', 1)[1].lower()
    safe_name = f"{file_hash}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.{ext}"
    
    fpath = os.path.join(UPLOAD_FOLDER, safe_name)
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    
    with open(fpath, 'wb') as out:
        out.write(file_bytes)
    
    size_kb = len(file_bytes) // 1024
    return ok({
        'filename': f.filename,
        'stored_as': safe_name,
        'path': f'/uploads/{safe_name}',
        'size_kb': size_kb
    })

# ── Scorecards ─────────────────────────────────────────────
@candidates_bp.route('/api/candidates/<int:cid>/scorecards', methods=['GET'])
@require_auth
def get_scorecards(cid):
    return ok(query("SELECT * FROM scorecards WHERE candidate_id=? ORDER BY created_at", (cid,)))

@candidates_bp.route('/api/candidates/<int:cid>/scorecards', methods=['POST'])
@require_role('admin', 'hr')
def add_scorecard(cid):
    d   = request.json or {}
    u   = get_current_user()
    sid = mutate(
        "INSERT INTO scorecards (candidate_id,interview,interviewer,comm,technical,fit,overall,notes,decision) "
        "VALUES (?,?,?,?,?,?,?,?,?)",
        (cid, d.get('interview', '1st Interview'),
         d.get('interviewer', u['name'] if u else 'HR'),
         d.get('comm', 0), d.get('technical', 0), d.get('fit', 0),
         d.get('overall', 0), d.get('notes', ''), d.get('decision', 'pending'))
    )
    # recalculate candidate avg scores
    sc = query("SELECT AVG(comm) ac, AVG(technical) at, AVG(fit) af FROM scorecards WHERE candidate_id=?",
               (cid,), one=True)
    mutate("UPDATE candidates SET score_comm=?, score_tech=?, score_fit=? WHERE id=?",
           (int(sc['ac'] or 0), int(sc['at'] or 0), int(sc['af'] or 0), cid))
    return ok({'id': sid})

# ── Offers ─────────────────────────────────────────────────
@candidates_bp.route('/api/candidates/<int:cid>/offer', methods=['POST'])
@require_role('admin', 'hr')
def create_offer(cid):
    d   = request.json or {}
    oid = mutate(
        "INSERT INTO offers (candidate_id,position,department,salary,start_date,reports_to,benefits,status) "
        "VALUES (?,?,?,?,?,?,?,?)",
        (cid, d.get('position', ''), d.get('department', ''), d.get('salary', ''),
         d.get('start_date', ''), d.get('reports_to', ''), d.get('benefits', ''), 'sent')
    )
    u = get_current_user()
    mutate("UPDATE candidates SET stage='offer' WHERE id=?", (cid,))
    mutate("INSERT INTO history (candidate_id,stage,note) VALUES (?,?,?)",
           (cid, 'offer', 'Job offer generated and sent'))
    audit_log(u['id'] if u else None, u['name'] if u else 'HR', 'create_offer', 'candidate', cid,
              details=f"Offer for {d.get('position')} — EGP {d.get('salary')}")
    # send offer email
    c = query("SELECT * FROM candidates WHERE id=?", (cid,), one=True)
    if c:
        body = (f"Dear {html.escape(c['name'])},<br><br>We are delighted to offer you the position of "
                f"<strong>{html.escape(d.get('position', ''))}</strong>.<br><br>"
                f"<strong>Start Date:</strong> {html.escape(d.get('start_date', 'TBD'))}<br>"
                f"<strong>Department:</strong> {html.escape(d.get('department', '—'))}<br>"
                f"<strong>Monthly Salary:</strong> EGP {html.escape(d.get('salary', '—'))}<br><br>"
                f"Please confirm your acceptance within 5 business days.")
        send_email_notification(c['email'], c['name'],
                                f"Job Offer — {d.get('position')}", body)
    return ok({'id': oid})

# ── Export CSV ─────────────────────────────────────────────
@candidates_bp.route('/api/export/candidates', methods=['GET'])
@require_auth
def export_candidates():
    import csv, io
    from flask import Response
    stage = request.args.get('stage')
    search = request.args.get('q', '').strip()
    # Pagination parameters
    page = int(request.args.get('page', 1))
    per_page = min(int(request.args.get('per_page', 1000)), 10000)  # Allow larger exports
    offset = (page - 1) * per_page

    # Base query with subquery for last_note
    sql = """
        SELECT c.*,
               (SELECT note FROM history h
                WHERE h.candidate_id = c.id
                ORDER BY h.created_at DESC
                LIMIT 1) as last_note
        FROM candidates c
        WHERE 1=1
    """
    count_sql = "SELECT COUNT(*) as total FROM candidates WHERE 1=1"
    args = []
    count_args = []

    if stage and stage != 'all':
        sql += " AND stage=?"
        count_sql += " AND stage=?"
        args.append(stage)
        count_args.append(stage)
    if search:
        sql += " AND (c.name LIKE ? OR c.email LIKE ? OR c.job_title LIKE ?)"
        count_sql += " AND (c.name LIKE ? OR c.email LIKE ? OR c.job_title LIKE ?)"
        search_term = f'%{search}%'
        args += [search_term] * 3
        count_args += [search_term] * 3

    dept_col, dept_val = get_department_filter()
    if dept_val:
        sql += " AND c.department_id=?"
        count_sql += " AND c.department_id=?"
        args.append(dept_val)
        count_args.append(dept_val)

    sql += " ORDER BY c.created_at DESC LIMIT ? OFFSET ?"
    args.extend([per_page, offset])

    rows = query(sql, args)
    total_result = query(count_sql, count_args, one=True)
    total = total_result['total']

    out   = io.StringIO()
    w     = csv.writer(out)
    w.writerow(['Name', 'Email', 'Phone', 'Position', 'Stage', 'Days',
                'Type', 'Comm%', 'Tech%', 'Fit%', 'CV', 'Source', 'Applied'])
    for r in rows:
        w.writerow([r['name'], r['email'], r['phone'] or '',
                    r['job_title'], r['stage'], r['days'],
                    'Technical' if r['technical'] else 'General',
                    r['score_comm'] or 0, r['score_tech'] or 0, r['score_fit'] or 0,
                    r['cv_filename'] or '', r['source'] or '',
                    str(r['created_at'] or '')[:10]])
    date = datetime.now().strftime('%Y-%m-%d')
    return Response('\ufeff' + out.getvalue(), mimetype='text/csv',
                    headers={'Content-Disposition': f'attachment;filename=candidates_{date}.csv'})
