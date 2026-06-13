"""
RecruitFlow — Database Layer
All modules import from here — never import sqlite3 directly.
"""
import sqlite3, os
from flask import g

DB_PATH = os.environ.get('DATABASE_PATH') or os.path.join(os.path.dirname(__file__), 'recruits.db')

# ── Connection ─────────────────────────────────────────────
def get_db():
    db = getattr(g, '_database', None)
    if db is None:
        db = g._database = sqlite3.connect(DB_PATH)
        db.row_factory   = sqlite3.Row
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA foreign_keys=ON")
    return db

def close_db(exception=None):
    db = getattr(g, '_database', None)
    if db: db.close()

# ── Query helpers ──────────────────────────────────────────
def query(sql, args=(), one=False):
    cur = get_db().execute(sql, args)
    rv  = cur.fetchall()
    return (dict(rv[0]) if rv else None) if one else [dict(r) for r in rv]

def mutate(sql, args=()):
    db  = get_db()
    cur = db.execute(sql, args)
    db.commit()
    return cur.lastrowid

# ── Common query builders ─────────────────────────────────
def get_candidate(cid):
    return query("SELECT * FROM candidates WHERE id=?", (cid,), one=True)

def get_job(jid):
    return query("SELECT * FROM jobs WHERE id=?", (jid,), one=True)

def get_email_settings():
    return query("SELECT * FROM email_settings WHERE id=1", one=True)

def get_reminder_settings():
    return query("SELECT * FROM reminder_settings WHERE id=1", one=True)

def get_department_email(dept_id):
    return query("SELECT email FROM department_emails WHERE department_id=?", (dept_id,), one=True)

def get_dept_name(dept_id):
    r = query("SELECT name FROM departments WHERE id=?", (dept_id,), one=True)
    return r['name'] if r else None

def get_dept_id(name):
    r = query("SELECT id FROM departments WHERE name=?", (name,), one=True)
    return r['id'] if r else None

def insert_history(cid, stage, note='', user_id=None, username=None):
    mutate("INSERT INTO history (candidate_id,stage,note,created_by,created_by_name) VALUES (?,?,?,?,?)",
           (cid, stage, note, user_id, username))

def insert_notification(cid, channel, title, body, sent=1, interview_id=None):
    return mutate(
        "INSERT INTO notifications (candidate_id,interview_id,channel,title,body,sent,email_sent) VALUES (?,?,?,?,?,?,?)",
        (cid, interview_id, channel, title, body, sent, sent if sent else 0)
    )

# ── Audit Log ──────────────────────────────────────────────
def audit_log(user_id, username, action, entity_type=None, entity_id=None, details=None, ip_address=None):
    if not user_id and not username:
        from flask import session as _session
        user_id = _session.get('user_id')
        if user_id:
            u = query("SELECT username FROM users WHERE id=?", (user_id,), one=True)
            username = u['username'] if u else None
    mutate(
        "INSERT INTO audit_log (user_id,username,action,entity_type,entity_id,details,ip_address) VALUES (?,?,?,?,?,?,?)",
        (user_id, username, action, entity_type, entity_id, details, ip_address)
    )

# ── Response helpers ───────────────────────────────────────
from flask import jsonify

def ok(data=None, **kw):
    p = {'success': True}
    if data is not None: p['data'] = data
    p.update(kw)
    return jsonify(p)

def err(msg, code=400):
    return jsonify({'success': False, 'error': msg}), code

# ── Schema (managed by Alembic migrations) ─────────────────
# All CREATE TABLE and CREATE INDEX statements are in
# migrations/versions/0664bab4bef7_initial_schema.py
# Run `alembic upgrade head` to apply schema changes.
SCHEMA = "-- Schema managed by Alembic -- see migrations/ folder"

SEED = """
INSERT OR IGNORE INTO departments (id,name) VALUES
  (1,'Technology'),(2,'Finance'),(3,'Human Resources'),
  (4,'Risk & Compliance'),(5,'Operations'),(6,'Legal'),
  (7,'Marketing'),(8,'Sales'),(9,'Research & Development'),
  (10,'Customer Service'),(11,'Procurement'),(12,'Supply Chain'),
  (13,'Administration'),(14,'Public Relations'),(15,'Quality Assurance'),
  (16,'Product Management'),(17,'Business Development'),(18,'Training & Development'),
  (19,'Security'),(20,'Internal Audit'),(21,'Strategy'),
  (22,'Data & Analytics'),(23,'Design'),(24,'Content');
INSERT OR IGNORE INTO users (username,password,role,name,email,user_type,department_id,manage_stages)
  VALUES ('admin','$2b$12$U2Bh.QOfgIjxaz/WYcrJLuXAVGUFzomcn9cqCVibLM0aSxeo1nR4q','admin','Admin','admin@recruitflow.com','hr',NULL,'[]');

INSERT OR IGNORE INTO users (id,username,password,role,name,email) VALUES
  (1,'admin','$2b$12$fxFfkMrS2tFYSeUeWdbRWOpr5CI5kbPxFldX3rwSk13RfTVra6roa','admin','System Admin','admin@company.com');
"""

def init_db():
    db = get_db()
    # Run Alembic migrations for schema management (handles CREATE TABLE + indexes)
    try:
        from alembic.config import Config as AlembicConfig
        from alembic import command
        _alembic_cfg = AlembicConfig(os.path.join(os.path.dirname(__file__), 'alembic.ini'))
        command.upgrade(_alembic_cfg, "head")
    except Exception as e:
        import logging
        logging.getLogger('recruitflow').exception(f"Alembic migration failed: {e}")

    # ── Migrate old schema columns ──────────────────────────
    cursor = db.execute("PRAGMA table_info(users)")
    user_cols = [row[1] for row in cursor.fetchall()]
    if 'failed_attempts' not in user_cols:
        db.execute("ALTER TABLE users ADD COLUMN failed_attempts INTEGER DEFAULT 0")
    if 'last_failed_at' not in user_cols:
        db.execute("ALTER TABLE users ADD COLUMN last_failed_at TEXT")
    if 'session_version' not in user_cols:
        db.execute("ALTER TABLE users ADD COLUMN session_version INTEGER DEFAULT 0")
    if 'user_type' not in user_cols:
        db.execute("ALTER TABLE users ADD COLUMN user_type TEXT DEFAULT 'hr'")
    if 'department_id' not in user_cols:
        db.execute("ALTER TABLE users ADD COLUMN department_id INTEGER")
    if 'manage_stages' not in user_cols:
        db.execute("ALTER TABLE users ADD COLUMN manage_stages TEXT DEFAULT '[]'")

    cursor = db.execute("PRAGMA table_info(jobs)")
    job_cols = [row[1] for row in cursor.fetchall()]
    if 'department_id' not in job_cols:
        db.execute("ALTER TABLE jobs ADD COLUMN department_id INTEGER")
    if 'role_purpose' not in job_cols:
        db.execute("ALTER TABLE jobs ADD COLUMN role_purpose TEXT")
    if 'key_responsibilities' not in job_cols:
        db.execute("ALTER TABLE jobs ADD COLUMN key_responsibilities TEXT")
    if 'qualifications' not in job_cols:
        db.execute("ALTER TABLE jobs ADD COLUMN qualifications TEXT")
    if 'location' not in job_cols:
        db.execute("ALTER TABLE jobs ADD COLUMN location TEXT DEFAULT ''")
    if 'experience_level' not in job_cols:
        db.execute("ALTER TABLE jobs ADD COLUMN experience_level TEXT DEFAULT ''")
    if 'salary_range' not in job_cols:
        db.execute("ALTER TABLE jobs ADD COLUMN salary_range TEXT DEFAULT ''")
    if 'vacancies' not in job_cols:
        db.execute("ALTER TABLE jobs ADD COLUMN vacancies INTEGER DEFAULT 1")
    if 'closing_date' not in job_cols:
        db.execute("ALTER TABLE jobs ADD COLUMN closing_date TEXT")
    if 'hide_fields' not in job_cols:
        db.execute("ALTER TABLE jobs ADD COLUMN hide_fields TEXT DEFAULT ''")
    if 'min_english' not in job_cols:
        db.execute("ALTER TABLE jobs ADD COLUMN min_english TEXT DEFAULT ''")
    if 'min_experience' not in job_cols:
        db.execute("ALTER TABLE jobs ADD COLUMN min_experience INTEGER DEFAULT 0")
    if 'min_education' not in job_cols:
        db.execute("ALTER TABLE jobs ADD COLUMN min_education TEXT DEFAULT ''")
    if 'require_driving_license' not in job_cols:
        db.execute("ALTER TABLE jobs ADD COLUMN require_driving_license INTEGER DEFAULT 0")
    if 'location_pref' not in job_cols:
        db.execute("ALTER TABLE jobs ADD COLUMN location_pref TEXT DEFAULT ''")

    cursor = db.execute("PRAGMA table_info(candidates)")
    cand_cols = [row[1] for row in cursor.fetchall()]
    if 'test_score' not in cand_cols:
        db.execute("ALTER TABLE candidates ADD COLUMN test_score INTEGER DEFAULT 0")
    if 'job_id' not in cand_cols:
        db.execute("ALTER TABLE candidates ADD COLUMN job_id INTEGER")
    if 'department_id' not in cand_cols:
        db.execute("ALTER TABLE candidates ADD COLUMN department_id INTEGER")
    if 'english_level' not in cand_cols:
        db.execute("ALTER TABLE candidates ADD COLUMN english_level TEXT")
    if 'experience_years' not in cand_cols:
        db.execute("ALTER TABLE candidates ADD COLUMN experience_years INTEGER")
    if 'education_level' not in cand_cols:
        db.execute("ALTER TABLE candidates ADD COLUMN education_level TEXT")
    if 'driving_license' not in cand_cols:
        db.execute("ALTER TABLE candidates ADD COLUMN driving_license INTEGER DEFAULT 0")
    if 'auto_rejected' not in cand_cols:
        db.execute("ALTER TABLE candidates ADD COLUMN auto_rejected INTEGER DEFAULT 0")
    if 'reject_reason' not in cand_cols:
        db.execute("ALTER TABLE candidates ADD COLUMN reject_reason TEXT")

    # ── Ensure all common departments exist ─────────────────
    for d in ['Technology','Finance','Human Resources','Risk & Compliance','Operations','Legal',
              'Marketing','Sales','Research & Development','Customer Service','Procurement',
              'Supply Chain','Administration','Public Relations','Quality Assurance',
              'Product Management','Business Development','Training & Development',
              'Security','Internal Audit','Strategy','Data & Analytics','Design','Content']:
        db.execute("INSERT OR IGNORE INTO departments (name) VALUES (?)", (d,))
    # Also migrate department names from jobs/offers that aren't in the standard list
    rows = db.execute("SELECT DISTINCT department FROM jobs WHERE department IS NOT NULL AND department!=''").fetchall()
    for r in rows:
        db.execute("INSERT OR IGNORE INTO departments (name) VALUES (?)", (r[0],))
    rows = db.execute("SELECT DISTINCT department FROM offers WHERE department IS NOT NULL AND department!=''").fetchall()
    for r in rows:
        db.execute("INSERT OR IGNORE INTO departments (name) VALUES (?)", (r[0],))

    # ── Migrate: link jobs to departments ───────────────────
    jobs_no_dept = db.execute("SELECT id, department FROM jobs WHERE department_id IS NULL AND department IS NOT NULL AND department!=''").fetchall()
    for j in jobs_no_dept:
        dept_row = db.execute("SELECT id FROM departments WHERE name=?", (j['department'],)).fetchone()
        if dept_row:
            db.execute("UPDATE jobs SET department_id=? WHERE id=?", (dept_row[0], j['id']))

    # ── Migrate: link candidates to jobs and departments ────
    cand_no_job = db.execute("SELECT id, job_title FROM candidates WHERE job_id IS NULL AND job_title IS NOT NULL AND job_title!=''").fetchall()
    for c in cand_no_job:
        job_row = db.execute("SELECT id, department_id FROM jobs WHERE title=? LIMIT 1", (c['job_title'],)).fetchone()
        if job_row:
            db.execute("UPDATE candidates SET job_id=?, department_id=? WHERE id=?", (job_row['id'], job_row['department_id'], c['id']))

    # ── Migrate old manager users to new system ─────────────
    old_managers = db.execute("SELECT id FROM users WHERE role='manager' AND (user_type IS NULL OR user_type='hr')").fetchall()
    for m in old_managers:
        db.execute("UPDATE users SET user_type='manager', manage_stages='[\"second\"]' WHERE id=?", (m['id'],))

    # ── Migrate reminder_settings: add admin_email if missing ──
    cursor = db.execute("PRAGMA table_info(reminder_settings)")
    remind_cols = [row[1] for row in cursor.fetchall()]
    if 'admin_email' not in remind_cols:
        db.execute("ALTER TABLE reminder_settings ADD COLUMN admin_email TEXT DEFAULT ''")

    # ── Migrate notifications: add interview_id if missing ──
    cursor = db.execute("PRAGMA table_info(notifications)")
    notif_cols = [row[1] for row in cursor.fetchall()]
    if 'interview_id' not in notif_cols:
        db.execute("ALTER TABLE notifications ADD COLUMN interview_id INTEGER REFERENCES interview_schedule(id) ON DELETE SET NULL")

    # Seed default users if table is empty
    user_count = db.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    if user_count == 0:
        db.executescript(SEED)

    # Seed all default templates (INSERT OR IGNORE so safe to run every time)
    _default_templates = [
        # ── Email ───────────────────────────────────────────────
        ('email', 'application_confirm', 'We received your application — {{position}}',
         'Dear {{name}},\n\nThank you for applying to the position of {{position}} at {{company}}.\n\nWe have successfully received your application and our HR team will carefully review your profile within 3 business days.\n\nYour Reference Number: {{ref_number}}\n\nYou will be notified at this email address regarding the next steps. In the meantime, feel free to reach out if you have any questions.\n\nWe appreciate your interest in joining our team.\n\nWarm regards,\nHR Team\n{{company}}',
         'name, position, company, ref_number'),
        ('email', 'phone', 'Phone Interview Invitation — {{position}}',
         'Dear {{name}},\n\nCongratulations! After reviewing your application for the position of {{position}}, we are pleased to invite you for a phone interview.\n\nInterview Details:\n📅 Date: {{date}}\n⏰ Time: {{time}}\n📞 Our team will call you on: {{phone}}\n\nPlease ensure your phone is available at the specified time. If you are unable to attend, kindly reply to this email at least 24 hours in advance.\n\nWe look forward to speaking with you.\n\nBest regards,\nHR Team\n{{company}}',
         'name, position, company, date, time, phone'),
        ('email', 'first', 'First Interview Invitation — {{position}}',
         'Dear {{name}},\n\nWe are pleased to inform you that you have successfully passed the initial screening for the {{position}} role.\n\nYou are invited for a First Interview with our team:\n\n📅 Date: {{date}}\n⏰ Time: {{time}}\n📍 Location: {{location}}\n👤 You will meet: {{interviewer}}\n\nPlease bring a copy of your CV and any relevant certifications.\n\nIf you have any questions or need to reschedule, please contact us at least 48 hours in advance.\n\nWe look forward to meeting you!\n\nBest regards,\nHR Team\n{{company}}',
         'name, position, company, date, time, location, interviewer'),
        ('email', 'second', 'Second Interview Invitation — {{position}}',
         'Dear {{name}},\n\nCongratulations on successfully completing your first interview for the {{position}} position!\n\nWe are pleased to invite you for a Second Interview with our hiring team:\n\n📅 Date: {{date}}\n⏰ Time: {{time}}\n📍 Location: {{location}}\n👤 Interviewer: {{interviewer}}\n\nThis interview will be a deeper discussion about your experience, technical skills, and how you would approach challenges in this role. It will last approximately 60–90 minutes.\n\nPlease confirm your attendance by replying to this email.\n\nBest regards,\nHR Team\n{{company}}',
         'name, position, company, date, time, location, interviewer'),
        ('email', 'third', 'Final Interview Invitation — {{position}}',
         'Dear {{name}},\n\nWe are delighted to inform you that you have progressed to the final stage of our selection process for the {{position}} role.\n\nYou are invited for a Final Interview with our Senior Leadership Team:\n\n📅 Date: {{date}}\n⏰ Time: {{time}}\n📍 Location: {{location}}\n👤 Panel: {{interviewer}}\n\nThis is the last stage of our hiring process. The interview will cover strategic thinking, leadership, and cultural fit. Duration: approximately 45–60 minutes.\n\nPlease confirm your attendance at your earliest convenience.\n\nCongratulations on reaching this stage — we are very impressed with your profile!\n\nBest regards,\nHR Team\n{{company}}',
         'name, position, company, date, time, location, interviewer'),
        ('email', 'test', 'Technical Assessment — {{position}}',
         'Dear {{name}},\n\nAs part of our hiring process for the {{position}} role, we would like you to complete a Technical Assessment.\n\nAssessment Details:\n🔗 Test Link: {{test_link}}\n⏱ Duration: {{duration}}\n📅 Deadline: {{date}}\n\nInstructions:\n• Ensure you have a stable internet connection before starting.\n• The test must be completed in one session.\n• Do not refresh the page or close the browser during the test.\n• Your answers will be auto-saved.\n\nIf you have any technical issues, please email us immediately at hr@{{company_domain}}\n\nGood luck! We look forward to reviewing your results.\n\nBest regards,\nHR Team\n{{company}}',
         'name, position, company, company_domain, test_link, duration, date'),
        ('email', 'offer', 'Official Job Offer — {{position}} at {{company}}',
         'Dear {{name}},\n\nOn behalf of the entire team at {{company}}, we are thrilled to extend to you an official offer for the position of {{position}}.\n\nOffer Details:\n💼 Position: {{position}}\n🏢 Department: {{department}}\n📅 Start Date: {{date}}\n💰 Monthly Gross Salary: EGP {{salary}}\n📋 Contract Type: Full-Time, Permanent\n\nBenefits Package:\n• Annual performance bonus\n• Health insurance (employee + family)\n• Transportation allowance\n• 21 days annual leave\n\nThe formal offer letter is attached to this email as a PDF. Please review it carefully and confirm your acceptance by replying to this email or signing and returning the attached document within 5 business days.\n\nWe are excited to welcome you to the team!\n\nWarm regards,\nHR Team\n{{company}}',
         'name, position, company, department, date, salary'),
        ('email', 'reject', 'Update on Your Application — {{position}}',
         'Dear {{name}},\n\nThank you sincerely for your interest in the {{position}} position at {{company}} and for taking the time to go through our selection process.\n\nAfter careful consideration of all candidates, we have decided to move forward with another applicant whose profile more closely matches our current requirements.\n\nThis was a very competitive process, and we were impressed by your experience and qualifications. We encourage you to apply for future positions that match your profile, and we will keep your CV on file for 6 months.\n\nWe wish you all the best in your career journey.\n\nKind regards,\nHR Team\n{{company}}',
         'name, position, company'),
        ('email', 'reminder', 'Reminder: Your Interview Tomorrow — {{position}}',
         'Dear {{name}},\n\nThis is a friendly reminder that your interview for the {{position}} position is scheduled for tomorrow.\n\nInterview Details:\n📅 Date: {{date}}\n⏰ Time: {{time}}\n📍 Location: {{location}}\n\nA few tips for tomorrow:\n✓ Arrive 10 minutes early\n✓ Bring a printed copy of your CV\n✓ Prepare questions to ask the panel\n\nWe look forward to seeing you tomorrow. If you have any last-minute questions, please do not hesitate to reach out.\n\nBest regards,\nHR Team\n{{company}}',
         'name, position, company, date, time, location'),
        # ── WhatsApp ────────────────────────────────────────────
        ('whatsapp', 'wa_phone', 'Phone Interview – WA',
         'Hello {{name}} 👋\n\nWe are reaching out from *{{company}} – HR Team*.\n\nWe have reviewed your application for *{{position}}* and we would love to schedule a phone interview with you!\n\n📅 *Date:* {{date}}\n⏰ *Time:* {{time}}\n📞 We will call you on this number.\n\nPlease reply *CONFIRM* to confirm or let us know if you need to reschedule.\n\nLooking forward to speaking with you! 😊',
         'name, position, company, date, time'),
        ('whatsapp', 'wa_interview', 'Interview Invite – WA',
         'Hello {{name}} 👋\n\nGreat news from *{{company}} – HR Team*! 🎉\n\nYou have been selected for a *{{stage}} Interview* for the *{{position}}* role.\n\n📅 *Date:* {{date}}\n⏰ *Time:* {{time}}\n📍 *Location:* {{location}}\n\nPlease reply to confirm your attendance. Full details have also been sent to your email.\n\nWe look forward to meeting you! 🤝',
         'name, position, company, stage, date, time, location'),
        ('whatsapp', 'wa_offer', 'Offer Congratulations – WA',
         'Hello {{name}} 🎊\n\nCongratulations from *{{company}}*!\n\nWe are absolutely thrilled to offer you the position of *{{position}}*! 🎉\n\nPlease check your email for the official offer letter and detailed terms.\n\nWe look forward to welcoming you to the team! 🙌\n\n— HR Team, {{company}}',
         'name, position, company'),
        ('whatsapp', 'wa_reminder', 'Reminder – WA',
         'Hello {{name}} 👋\n\nJust a quick reminder from *{{company}} – HR Team*:\n\nYour *{{stage}} Interview* for *{{position}}* is tomorrow!\n\n📅 *{{date}}* at *{{time}}*\n📍 {{location}}\n\nSee you then! 😊 Reply if you have any questions.',
         'name, position, company, stage, date, time, location'),
        ('whatsapp', 'wa_test', 'Technical Test – WA',
         'Hello {{name}} 👋\n\nThis is *{{company}} – HR Team*.\n\nYour *Technical Assessment* for the *{{position}}* role is ready:\n\n🔗 *Test Link:* {{test_link}}\n⏱ *Duration:* {{duration}}\n📅 *Deadline:* {{date}}\n\nGood luck! 💪 Feel free to reach out if you face any issues.',
         'name, position, company, test_link, duration, date'),
        # ── SMS ────────────────────────────────────────────────
        ('sms', 'sms_confirm', 'Application Confirm – SMS',
         '{{company}}: Hi {{name}}, your application for {{position}} has been received. Ref: {{ref_number}}. We will contact you within 3 business days.',
         'name, position, company, ref_number'),
        ('sms', 'sms_interview', 'Interview Scheduled – SMS',
         '{{company}} HR: Hi {{name}}, your {{stage}} Interview for {{position}} is on {{date}} at {{time}} - {{location}}. Reply CONFIRM or call us to reschedule.',
         'name, position, company, stage, date, time, location'),
        ('sms', 'sms_reminder', 'Reminder – SMS',
         '{{company}} HR: Reminder - {{name}}, your interview for {{position}} is TOMORROW {{date}} at {{time}}. Location: {{location}}. Questions? Call HR.',
         'name, position, company, date, time, location'),
        ('sms', 'sms_offer', 'Offer – SMS',
         '{{company}}: Congratulations {{name}}! We are pleased to offer you the {{position}} role. Check your email for the official offer letter. Welcome to the team!',
         'name, position, company'),
    ]
    for ch, key, subject, body, vars_ in _default_templates:
        db.execute(
            "INSERT OR IGNORE INTO email_templates (channel,key,subject,body,variables) VALUES (?,?,?,?,?)",
            (ch, key, subject, body, vars_)
        )

    db.commit()
