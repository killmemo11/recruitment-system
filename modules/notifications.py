"""
RecruitFlow — Notifications Module
Handles: send email (SMTP), notification log, WhatsApp/SMS copy
"""
import smtplib, base64, os, hashlib, time
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime, timedelta
from flask import Blueprint, request, current_app
from database import query, mutate, ok, err, get_candidate, get_email_settings, get_reminder_settings, get_department_email, insert_notification
from modules.auth import require_auth, require_role
from html import escape as html_escape


notifications_bp = Blueprint('notifications', __name__)

# ── SMTP Password Encryption (AES-GCM via Fernet) ──────────
_ENCRYPT_PREFIX = 'enc::'   # Legacy XOR (SHA-256) — backward compat only
_ENCRYPT2_PREFIX = 'enc2::' # Legacy XOR (PBKDF2) — decrypt only
_ENCRYPT3_PREFIX = 'enc3::' # Current AES-GCM via Fernet

def _get_fernet():
    from cryptography.fernet import Fernet
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    key = os.environ.get('SECRET_KEY', '')
    salt = b'recruitflow_fernet_salt'
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=100000)
    return Fernet(base64.urlsafe_b64encode(kdf.derive(key.encode())))

def encrypt_smtp_password(plaintext: str) -> str:
    if not plaintext:
        return ''
    if plaintext.startswith(_ENCRYPT_PREFIX) or plaintext.startswith(_ENCRYPT2_PREFIX) or plaintext.startswith(_ENCRYPT3_PREFIX):
        return plaintext
    f = _get_fernet()
    return _ENCRYPT3_PREFIX + f.encrypt(plaintext.encode()).decode()

def decrypt_smtp_password(ciphertext: str) -> str:
    if not ciphertext:
        return ''
    # Plaintext — not encrypted
    if not ciphertext.startswith(_ENCRYPT_PREFIX) and not ciphertext.startswith(_ENCRYPT2_PREFIX) and not ciphertext.startswith(_ENCRYPT3_PREFIX):
        return ciphertext
    # Current format (enc3::) — Fernet AES-GCM
    if ciphertext.startswith(_ENCRYPT3_PREFIX):
        f = _get_fernet()
        return f.decrypt(ciphertext[len(_ENCRYPT3_PREFIX):].encode()).decode()
    # Legacy enc2:: format (PBKDF2 + XOR) — backward compat
    if ciphertext.startswith(_ENCRYPT2_PREFIX):
        raw = base64.b64decode(ciphertext[len(_ENCRYPT2_PREFIX):])
        salt, encrypted = raw[:16], raw[16:]
        key = hashlib.pbkdf2_hmac('sha256', os.environ.get('SECRET_KEY', '').encode(), salt, 100000, dklen=32)
        data = bytes([encrypted[i] ^ key[i % len(key)] for i in range(len(encrypted))])
        return data.decode()
    # Legacy enc:: format (SHA-256 + XOR) — backward compat
    b64 = ciphertext[len(_ENCRYPT_PREFIX):]
    key = hashlib.sha256(os.environ.get('SECRET_KEY', '').encode()).digest()
    data = base64.b64decode(b64)
    decrypted = bytes([data[i] ^ key[i % len(key)] for i in range(len(data))])
    return decrypted.decode()

# ── Email engine ───────────────────────────────────────────
import time
_email_config_cache = {'data': None, 'timestamp': 0}
EMAIL_CONFIG_CACHE_TTL = 300  # 5 minutes

def get_email_config():
    global _email_config_cache
    now = time.time()
    if _email_config_cache['data'] is None or now - _email_config_cache['timestamp'] > EMAIL_CONFIG_CACHE_TTL:
        row = query("SELECT * FROM email_settings WHERE id=1", one=True)
        if row and row.get('enabled') and row.get('smtp_user'):
            row['smtp_pass'] = decrypt_smtp_password(row.get('smtp_pass', ''))
            _email_config_cache = {'data': row, 'timestamp': now}
        else:
            _email_config_cache = {'data': None, 'timestamp': now}
    return _email_config_cache['data']

def send_email_notification_sync(to_email, to_name, subject, body_html, body_text=None):
    """
    Send email via configured SMTP synchronously.
    Returns (success: bool, message: str)
    """
    cfg = get_email_config()
    if not cfg:
        return False, 'Email not configured'
    try:
        msg            = MIMEMultipart('alternative')
        msg['Subject'] = subject
        msg['From']    = f"{cfg.get('from_name', 'RecruitFlow HR')} <{cfg['smtp_user']}>"
        msg['To']      = f"{to_name} <{to_email}>"
        if body_text:
            msg.attach(MIMEText(body_text, 'plain'))
        html = f"""
        <html><body style="font-family:Arial,sans-serif;max-width:600px;margin:0 auto;color:#333">
          <div style="background:#1a3a7a;padding:20px;text-align:center">
            <h2 style="color:#fff;margin:0">{html_escape(cfg.get('from_name', 'RecruitFlow HR'))}</h2>
            <p style="color:rgba(255,255,255,.7);margin:4px 0;font-size:13px">Human Resources</p>
          </div>
          <div style="padding:28px;background:#fff;line-height:1.7">{body_html}</div>
          <div style="background:#f7f8fc;padding:14px;text-align:center;font-size:11px;color:#888">
            This email was sent by {html_escape(cfg.get('from_name', 'RecruitFlow HR'))} System.
          </div>
        </body></html>"""
        msg.attach(MIMEText(html, 'html'))
        with smtplib.SMTP(cfg['smtp_host'], int(cfg['smtp_port'])) as server:
            server.ehlo()
            server.starttls()
            server.login(cfg['smtp_user'], cfg['smtp_pass'])
            server.sendmail(cfg['smtp_user'], to_email, msg.as_string())
        return True, 'sent'
    except Exception as e:
        return False, str(e)

def send_email_notification(to_email, to_name, subject, body_html, body_text=None):
    """
    Send email via configured SMTP (async if Celery available, otherwise sync).
    Returns (success: bool, message: str) or Celery AsyncResult if async
    """
    # Try to use Celery for async processing if available
    try:
        from celery import current_app as celery_current_app
        # Check if we're in a Celery worker context
        if celery_current_app and hasattr(celery_current_app, 'amqp'):
            # We're in a Celery worker, send synchronously
            return send_email_notification_sync(to_email, to_name, subject, body_html, body_text)
    except ImportError:
        pass  # Celery not available, fall back to sync
    except Exception:
        pass  # Any other error, fall back to sync

    # If we have Flask app context, try to use Celery for async
    try:
        from flask import current_app as flask_current_app
        if flask_current_app:
            # Check if Celery is configured for this app
            celery = getattr(flask_current_app, 'celery', None)
            if celery:
                # Send task asynchronously
                return send_email_task.delay(to_email, to_name, subject, body_html, body_text)
    except Exception:
        pass  # Fall back to sync if anything fails

    # Default to synchronous sending
    return send_email_notification_sync(to_email, to_name, subject, body_html, body_text)

# Celery task for async email sending (using shared_task avoids circular import)
from celery import shared_task

@shared_task(bind=True)
def send_email_task(self, to_email, to_name, subject, body_html, body_text=None):
    """Celery task for sending emails asynchronously."""
    return send_email_notification_sync(to_email, to_name, subject, body_html, body_text)


# ── Routes ─────────────────────────────────────────────────
@notifications_bp.route('/api/notifications', methods=['GET'])
@require_auth
def list_notifications():
    # Pagination parameters — default 100 so frontend gets all records in one shot
    page = int(request.args.get('page', 1))
    per_page = min(int(request.args.get('per_page', 100)), 500)
    offset = (page - 1) * per_page

    rows = query("""
        SELECT n.*, c.name candidate_name, c.email, c.phone,
               i.stage as interview_stage, i.type as interview_type,
               i.date as interview_date, i.time as interview_time,
               i.meeting_link as interview_link, i.address as interview_address,
               i.dress_code as interview_dress_code, i.status as interview_status,
               i.candidate_id as interview_cid
        FROM notifications n
        LEFT JOIN candidates c ON c.id = n.candidate_id
        LEFT JOIN interview_schedule i ON i.id = n.interview_id
        ORDER BY n.created_at DESC
        LIMIT ? OFFSET ?
    """, (per_page, offset))

    # Get total count for pagination
    total_result = query("SELECT COUNT(*) as total FROM notifications", one=True)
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

# ── Unified Notification Send ────────────────────────────
@notifications_bp.route('/api/notifications/send', methods=['POST'])
@require_role('admin', 'hr')
def send_notification_unified():
    """
    Unified endpoint for ALL notifications.
    Types: interview, test, offer, rejection, custom
    Mode: draft (create record only) / send (create + deliver)
    """
    import json as _json
    from modules.auth import get_current_user
    d = request.json or {}
    ntype       = d.get('type', 'custom')
    cid         = d.get('candidate_id')
    channel     = d.get('channel', 'email')
    template_key = d.get('template_key', '')
    variables   = d.get('variables', {})
    mode        = d.get('mode', 'draft')
    if not cid:
        return err('candidate_id is required')
    candidate = get_candidate(cid)
    if not candidate:
        return err('Candidate not found')

    # ── Resolve template variables ──
    if candidate.get('job_title'):
        variables.setdefault('position', candidate['job_title'])
    variables.setdefault('name', candidate['name'])
    variables.setdefault('company', 'Export Credit Guarantee (EGE)')
    variables.setdefault('company_domain', 'ege.com.eg')
    variables.setdefault('phone', candidate.get('phone') or '[Phone]')
    variables.setdefault('date', d.get('date', '[Date]'))
    variables.setdefault('time', d.get('time', '[Time]'))
    variables.setdefault('duration', str(d.get('duration', 60)) + ' minutes')
    variables.setdefault('stage', d.get('stage', candidate.get('stage', '')))
    variables.setdefault('salary', d.get('salary', '[Salary]'))
    variables.setdefault('department', d.get('department', candidate.get('department') or '[Department]'))
    variables.setdefault('test_link', d.get('test_link', '[Test Link]'))
    variables.setdefault('location', d.get('address', d.get('location', '[Location]')))
    variables.setdefault('meeting_link', d.get('meeting_link', '[Meeting Link]'))
    variables.setdefault('interviewer', d.get('interviewer', '[Interviewer]'))

    # ── Render title + body from template ──
    title = d.get('title', '')
    body  = d.get('body', '')
    # Apply variable substitution
    for k, v in variables.items():
        placeholder = '{{' + k + '}}'
        if placeholder in title:
            title = title.replace(placeholder, str(v))
        if placeholder in body:
            body = body.replace(placeholder, str(v))

    email_sent = 0
    sent_flag  = 1 if mode == 'send' else 0
    iid = None

    if ntype == 'interview':
        # ── Create interview record ──
        from modules.interviews import generate_meeting_link, send_interview_invites
        stage      = d.get('stage', candidate.get('stage', 'phone'))
        itype      = d.get('interview_type', 'online')
        date       = d.get('date', '')
        time       = d.get('time', '')
        duration   = int(d.get('duration', 60))
        if not date or not time:
            return err('date and time are required for interview type')

        meeting_link = d.get('meeting_link', '')
        if itype == 'online' and not meeting_link:
            meeting_link = generate_meeting_link()

        # Auto-move candidate stage
        if candidate['stage'] != stage:
            mutate("UPDATE candidates SET stage=? WHERE id=?", (stage, cid))
            mutate("INSERT INTO history (candidate_id,stage,note) VALUES (?,?,?)",
                   (cid, stage, 'Interview scheduled'))

        iid = mutate("""INSERT INTO interview_schedule
            (candidate_id, job_title, stage, type, date, time, duration, meeting_link, address, dress_code, notes)
            VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (cid, candidate.get('job_title', ''), stage, itype, date, time,
             duration, meeting_link, d.get('address', ''), d.get('dress_code', ''), d.get('notes', '')))

        interview = query("SELECT * FROM interview_schedule WHERE id=?", (iid,), one=True)
        interview['candidate_name'] = candidate['name']

        # Build attendees
        attendees = [{'name': candidate['name'], 'email': candidate['email'], 'role': 'candidate'}]
        hr_row = get_reminder_settings()
        if hr_row and hr_row.get('hr_email'):
            attendees.append({'name': 'HR', 'email': hr_row['hr_email'], 'role': 'hr'})
        if hr_row and hr_row.get('admin_email'):
            attendees.append({'name': 'Admin', 'email': hr_row['admin_email'], 'role': 'admin'})
        dept_id = candidate.get('department_id')
        if dept_id:
            dept_row = get_department_email(dept_id)
            if dept_row and dept_row.get('email'):
                attendees.append({'name': 'Dept Manager', 'email': dept_row['email'], 'role': 'manager'})
        for att in attendees:
            mutate("INSERT INTO interview_attendees (interview_id, name, email, role) VALUES (?,?,?,?)",
                   (iid, att['name'], att['email'], att['role']))

        if mode == 'send':
            send_interview_invites(interview, attendees)

    elif ntype == 'rejection':
        # ── Rejection — just send notification, auto-move stage ──
        stage = 'rejected'
        if candidate['stage'] != stage:
            mutate("UPDATE candidates SET stage=? WHERE id=?", (stage, cid))
            mutate("INSERT INTO history (candidate_id,stage,note) VALUES (?,?,?)",
                   (cid, stage, 'Application rejected'))

    # ── Create notification record ──
    nid = mutate(
        "INSERT INTO notifications (candidate_id, interview_id, channel, title, body, sent, email_sent) VALUES (?,?,?,?,?,?,?)",
        (cid, iid, channel, title, body, sent_flag, 0)
    )

    # ── Send if mode == 'send' and channel is email ──
    if mode == 'send' and channel == 'email' and candidate.get('email'):
        body_html = html_escape(body).replace('\n', '<br>')
        result = send_email_notification(candidate['email'], candidate['name'], title, body_html, body)
        if isinstance(result, tuple):
            sent, _ = result
        else:
            sent = True
        email_sent = 1 if sent else 0
        mutate("UPDATE notifications SET email_sent=? WHERE id=?", (email_sent, nid))

    # ── Audit log ──
    try:
        u = get_current_user()
        audit_log(u['id'] if u else None, u['name'] if u else 'HR',
                  f'notification_{ntype}', 'notification', nid,
                  ip_address=request.remote_addr or '')
    except Exception:
        pass

    return ok({'id': nid, 'interview_id': iid, 'email_sent': email_sent})

# ── Legacy send (kept for compatibility) ──
@notifications_bp.route('/api/notifications', methods=['POST'])
@require_role('admin', 'hr')
def send_notification():
    d   = request.json or {}
    cid = d.get('candidate_id')
    ch  = d.get('channel', 'email')
    if not cid or not d.get('title'):
        return err('candidate_id and title are required')
    body       = d.get('body', '')
    email_sent = 0
    if ch == 'email':
        c = query("SELECT * FROM candidates WHERE id=?", (cid,), one=True)
        if c and c.get('email'):
            body_html  = html_escape(body).replace('\n', '<br>')
            result = send_email_notification(c['email'], c['name'], d['title'], body_html, body)
            if isinstance(result, tuple):
                sent, _ = result
            else:
                sent = True
            email_sent = 1 if sent else 0
    interview_id = d.get('interview_id')
    nid = mutate(
        "INSERT INTO notifications (candidate_id,interview_id,channel,title,body,sent,email_sent) VALUES (?,?,?,?,?,?,?)",
        (cid, interview_id, ch, d['title'], body, 1, email_sent)
    )
    return ok({'id': nid, 'email_sent': email_sent})

@notifications_bp.route('/api/notifications/<int:nid>/sent', methods=['POST'])
@require_role('admin', 'hr')
def mark_sent(nid):
    n = query("SELECT * FROM notifications WHERE id=?", (nid,), one=True)
    if not n:
        return err('Notification not found')
    # If this is an interview draft, send the actual invites
    if n.get('interview_id') and not n.get('sent'):
        from modules.interviews import send_interview_invites_by_notification
        result = send_interview_invites_by_notification(n['interview_id'])
        if result:
            mutate("UPDATE notifications SET sent=1, email_sent=1 WHERE id=?", (nid,))
            return ok({'id': nid, 'sent': True, 'message': 'Interview invites sent!'})
        else:
            return err('Failed to send interview invites')
    mutate("UPDATE notifications SET sent=1 WHERE id=?", (nid,))
    return ok({'id': nid, 'sent': True})

# ── Email Settings ─────────────────────────────────────────
@notifications_bp.route('/api/settings/email', methods=['GET'])
@require_role('admin', 'hr')
def get_email_settings():
    row = query("SELECT id,smtp_host,smtp_port,smtp_user,from_name,enabled FROM email_settings WHERE id=1",
                one=True)
    return ok(row)

def validate_email_config(cfg: dict) -> tuple[bool, str]:
    """Validate SMTP configuration settings"""
    if not cfg:
        return False, 'Email settings cannot be empty'
    if not cfg.get('smtp_host'):
        return False, 'SMTP Host is required'
    if not cfg.get('smtp_user') or '@' not in cfg.get('smtp_user', ''):
        return False, 'Invalid SMTP email address'
    if not cfg.get('smtp_pass'):
        return False, 'SMTP password is required'
    try:
        port = int(cfg.get('smtp_port', 0))
    except (ValueError, TypeError):
        return False, 'SMTP Port must be a number'
    if port not in [25, 465, 587, 2525]:
        return False, f'SMTP Port {port} is unusual (Standard ports: 25, 465, 587, 2525)'
    return True, ''

@notifications_bp.route('/api/settings/email', methods=['POST'])
@require_role('admin', 'hr')
def save_email_settings():
    d = request.json or {}
    
    # Validate email settings if enabled
    if d.get('enabled'):
        is_valid, error = validate_email_config(d)
        if not is_valid:
            return err(f'Email settings incomplete: {error}')
    
    # Preserve existing password if new one is empty
    smtp_pass = d.get('smtp_pass', '')
    if not smtp_pass:
        existing = query("SELECT smtp_pass FROM email_settings WHERE id=1", one=True)
        if existing:
            smtp_pass = existing['smtp_pass']
    encrypted_pass = encrypt_smtp_password(smtp_pass)
    
    # Ensure row exists (INSERT if not, UPDATE if yes)
    row = query("SELECT id FROM email_settings WHERE id=1", one=True)
    if row:
        mutate("""UPDATE email_settings
                  SET smtp_host=?, smtp_port=?, smtp_user=?, smtp_pass=?,
                      from_name=?, enabled=?, updated_at=datetime('now')
                  WHERE id=1""",
               (d.get('smtp_host', 'smtp.gmail.com'), int(d.get('smtp_port', 587)),
                d.get('smtp_user', ''), encrypted_pass,
                d.get('from_name', 'RecruitFlow HR'), 1 if d.get('enabled') else 0))
    else:
        mutate("""INSERT INTO email_settings (id, smtp_host, smtp_port, smtp_user, smtp_pass, from_name, enabled)
                  VALUES (1, ?, ?, ?, ?, ?, ?)""",
               (d.get('smtp_host', 'smtp.gmail.com'), int(d.get('smtp_port', 587)),
                d.get('smtp_user', ''), encrypted_pass,
                d.get('from_name', 'RecruitFlow HR'), 1 if d.get('enabled') else 0))
    # Invalidate email config cache
    global _email_config_cache
    _email_config_cache = {'data': None, 'timestamp': 0}
    return ok({'message': 'Email settings saved'})

@notifications_bp.route('/api/settings/email/test', methods=['POST'])
@require_role('admin', 'hr')
def test_email():
    d  = request.json or {}
    to = d.get('to', '')
    if not to: return err('Recipient email required')
    sent, msg = send_email_notification(
        to, 'Test User', 'RecruitFlow — Test Email',
        '<p>This is a test email from your <strong>RecruitFlow</strong> system. ✅</p>'
    )
    if sent: return ok({'message': f'Test email sent to {to}'})
    return err(f'Send failed: {msg}')

@notifications_bp.route('/api/notifications/test-send', methods=['POST'])
@require_role('admin', 'hr')
def test_send_notification():
    d = request.json or {}
    to = d.get('to_email', '')
    if not to: return err('Recipient email required')
    cfg = get_email_config()
    if not cfg:
        return err('Email not configured — set up SMTP in Settings first')
    subject = d.get('subject', 'RecruitFlow — Test')
    body = d.get('body', '')
    body_html = html_escape(body).replace('\n', '<br>')
    sent, msg = send_email_notification_sync(to, 'Test', subject, body_html, body)
    if sent: return ok({'message': f'Test email sent to {to}'})
    return err(f'Send failed: {msg}')

# ── Email Templates CRUD ──────────────────────────────────
@notifications_bp.route('/api/templates', methods=['GET'])
@require_role('admin', 'hr')
def list_templates():
    rows = query("SELECT * FROM email_templates ORDER BY channel, key")
    return ok(rows)

@notifications_bp.route('/api/templates', methods=['POST'])
@require_role('admin', 'hr')
def create_template():
    d = request.json or {}
    if not d.get('key') or not d.get('subject') or not d.get('body'):
        return err('key, subject, and body are required')
    existing = query("SELECT id FROM email_templates WHERE key=?", (d['key'],), one=True)
    if existing:
        return err(f"Template '{d['key']}' already exists")
    tid = mutate(
        "INSERT INTO email_templates (channel,key,subject,body,variables) VALUES (?,?,?,?,?)",
        (d.get('channel', 'email'), d['key'], d['subject'], d['body'], d.get('variables', ''))
    )
    return ok({'id': tid})

@notifications_bp.route('/api/templates/<int:tid>', methods=['PUT'])
@require_role('admin', 'hr')
def update_template(tid):
    d = request.json or {}
    fields = []
    args = []
    for col in ('channel', 'key', 'subject', 'body', 'variables'):
        if col in d:
            fields.append(f"{col}=?")
            args.append(d[col])
    if not fields:
        return err('No fields to update')
    args.append(tid)
    mutate(f"UPDATE email_templates SET {', '.join(fields)}, updated_at=datetime('now') WHERE id=?", args)
    return ok({'id': tid})

@notifications_bp.route('/api/templates/<int:tid>', methods=['DELETE'])
@require_role('admin', 'hr')
def delete_template(tid):
    mutate("DELETE FROM email_templates WHERE id=?", (tid,))
    return ok({'deleted': tid})

# ── Reminder Settings ─────────────────────────────────────
@notifications_bp.route('/api/settings/reminder', methods=['GET'])
@require_role('admin', 'hr')
def get_reminder_settings():
    row = query("SELECT id,hr_email,admin_email,enabled,days FROM reminder_settings WHERE id=1", one=True)
    return ok(row)

@notifications_bp.route('/api/settings/reminder', methods=['POST'])
@require_role('admin', 'hr')
def save_reminder_settings():
    d = request.json or {}
    row = query("SELECT id FROM reminder_settings WHERE id=1", one=True)
    if row:
        mutate("""UPDATE reminder_settings
                  SET hr_email=?, admin_email=?, enabled=?, days=?, updated_at=datetime('now')
                  WHERE id=1""",
               (d.get('hr_email', ''), d.get('admin_email', ''),
                1 if d.get('enabled') else 0, int(d.get('days', 3))))
    else:
        mutate("""INSERT INTO reminder_settings (id, hr_email, admin_email, enabled, days)
                  VALUES (1, ?, ?, ?, ?)""",
               (d.get('hr_email', ''), d.get('admin_email', ''),
                1 if d.get('enabled') else 0, int(d.get('days', 3))))
    return ok({'message': 'Reminder settings saved'})

@notifications_bp.route('/api/reminders/check', methods=['POST'])
@require_role('admin', 'hr')
def check_reminders():
    cfg = query("SELECT * FROM reminder_settings WHERE id=1", one=True)
    if not cfg or not cfg.get('enabled') or not cfg.get('hr_email'):
        return ok({'sent': 0, 'message': 'Reminder not configured'})

    threshold_days = int(cfg['days'])
    hr_email = cfg['hr_email']
    since = (datetime.utcnow() - timedelta(days=threshold_days)).strftime('%Y-%m-%d %H:%M:%S')

    candidates_stuck = query("""
        SELECT c.id, c.name, c.job_title, c.stage, h.created_at as stage_since
        FROM candidates c
        JOIN history h ON h.candidate_id = c.id
        WHERE c.stage = 'phone'
          AND h.stage = 'phone'
          AND h.created_at <= ?
          AND h.id = (
              SELECT MAX(h2.id) FROM history h2
              WHERE h2.candidate_id = c.id AND h2.stage = 'phone'
          )
        ORDER BY h.created_at ASC
    """, (since,))

    if not candidates_stuck:
        return ok({'sent': 0, 'message': 'No overdue candidates'})

    rows = query("SELECT smtp_host,smtp_port,smtp_user,smtp_pass,from_name,enabled FROM email_settings WHERE id=1", one=True)
    if not rows or not rows.get('enabled'):
        return ok({'sent': 0, 'message': 'Email not configured'})

    sent_count = 0
    for c in candidates_stuck:
        days_waiting = (datetime.utcnow() - datetime.strptime(c['stage_since'], '%Y-%m-%d %H:%M:%S')).days
        subject = f"Reminder: {c['name']} in Phone Interview for {days_waiting} days"
        body = (
            f"<p>Hi,</p>"
            f"<p><strong>{html_escape(c['name'])}</strong> has been in <strong>Phone Interview</strong> stage "
            f"for <strong>{days_waiting} days</strong> (job: {html_escape(c['job_title'])}).</p>"
            f"<p>Please follow up to move them to the next stage or take action.</p>"
            f"<p>Best regards,<br>RecruitFlow System</p>"
        )
        sent, _ = send_email_notification(hr_email, 'HR Team', subject, body)
        if sent:
            sent_count += 1

    return ok({'sent': sent_count, 'total': len(candidates_stuck)})

# ── Department Emails ─────────────────────────────────────
@notifications_bp.route('/api/settings/department-emails', methods=['GET'])
@require_role('admin', 'hr')
def get_department_emails():
    rows = query("""
        SELECT de.id, de.department_id, d.name as department_name, de.email
        FROM department_emails de
        RIGHT JOIN departments d ON d.id = de.department_id
        ORDER BY d.name
    """)
    return ok(rows)

@notifications_bp.route('/api/settings/department-emails', methods=['POST'])
@require_role('admin', 'hr')
def save_department_emails():
    d = request.json or {}
    items = d.get('items', [])
    for item in items:
        dept_id = item.get('department_id')
        email = item.get('email', '')
        if not dept_id:
            continue
        existing = query("SELECT id FROM department_emails WHERE department_id=?", (dept_id,), one=True)
        if existing:
            mutate("UPDATE department_emails SET email=?, updated_at=datetime('now') WHERE department_id=?",
                   (email, dept_id))
        else:
            mutate("INSERT INTO department_emails (department_id, email) VALUES (?, ?)",
                   (dept_id, email))
    return ok({'message': 'Department emails saved'})
