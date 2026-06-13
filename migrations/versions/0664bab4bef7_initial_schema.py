"""initial_schema — all RecruitFlow tables

Revision ID: 0664bab4bef7
Revises: 
Create Date: 2026-06-13 17:45:46.723803

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = '0664bab4bef7'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


TABLES = [
    ('''departments''', '''CREATE TABLE IF NOT EXISTS departments (
        id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE NOT NULL)'''),
    ('''users''', '''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL, role TEXT DEFAULT 'hr', name TEXT, email TEXT,
        active INTEGER DEFAULT 1, created_at TEXT DEFAULT (datetime('now')),
        failed_attempts INTEGER DEFAULT 0, last_failed_at TEXT,
        session_version INTEGER DEFAULT 0, user_type TEXT DEFAULT 'hr',
        department_id INTEGER, manage_stages TEXT DEFAULT '[]')'''),
    ('''jobs''', '''CREATE TABLE IF NOT EXISTS jobs (
        id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL,
        department TEXT, department_id INTEGER, type TEXT DEFAULT 'Full-Time',
        technical INTEGER DEFAULT 0, status TEXT DEFAULT 'active',
        role_purpose TEXT, key_responsibilities TEXT, qualifications TEXT,
        location TEXT DEFAULT '', experience_level TEXT DEFAULT '',
        salary_range TEXT DEFAULT '', vacancies INTEGER DEFAULT 1,
        closing_date TEXT, hide_fields TEXT DEFAULT '',
        min_english TEXT DEFAULT '', min_experience INTEGER DEFAULT 0,
        min_education TEXT DEFAULT '', require_driving_license INTEGER DEFAULT 0,
        location_pref TEXT DEFAULT '', created_at TEXT DEFAULT (datetime('now')))'''),
    ('''candidates''', '''CREATE TABLE IF NOT EXISTS candidates (
        id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
        email TEXT NOT NULL, phone TEXT, job_title TEXT, job_id INTEGER,
        department_id INTEGER, stage TEXT DEFAULT 'applied',
        technical INTEGER DEFAULT 0, notes TEXT, days INTEGER DEFAULT 0,
        cv_filename TEXT, cv_path TEXT, score_comm INTEGER DEFAULT 0,
        score_tech INTEGER DEFAULT 0, score_fit INTEGER DEFAULT 0,
        test_done INTEGER DEFAULT 0, test_score INTEGER DEFAULT 0,
        source TEXT DEFAULT 'Portal', english_level TEXT,
        experience_years INTEGER, education_level TEXT,
        driving_license INTEGER DEFAULT 0, auto_rejected INTEGER DEFAULT 0,
        reject_reason TEXT, created_at TEXT DEFAULT (datetime('now')))'''),
    ('''history''', '''CREATE TABLE IF NOT EXISTS history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        candidate_id INTEGER REFERENCES candidates(id) ON DELETE CASCADE,
        stage TEXT, note TEXT, created_by TEXT DEFAULT 'system',
        created_at TEXT DEFAULT (datetime('now')))'''),
    ('''notifications''', '''CREATE TABLE IF NOT EXISTS notifications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        candidate_id INTEGER REFERENCES candidates(id) ON DELETE CASCADE,
        interview_id INTEGER REFERENCES interview_schedule(id) ON DELETE SET NULL,
        channel TEXT, title TEXT, body TEXT, sent INTEGER DEFAULT 1,
        email_sent INTEGER DEFAULT 0,
        created_at TEXT DEFAULT (datetime('now')))'''),
    ('''scorecards''', '''CREATE TABLE IF NOT EXISTS scorecards (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        candidate_id INTEGER REFERENCES candidates(id) ON DELETE CASCADE,
        interview TEXT, interviewer TEXT, comm INTEGER DEFAULT 0,
        technical INTEGER DEFAULT 0, fit INTEGER DEFAULT 0,
        overall INTEGER DEFAULT 0, notes TEXT, decision TEXT DEFAULT 'pending',
        created_at TEXT DEFAULT (datetime('now')))'''),
    ('''offers''', '''CREATE TABLE IF NOT EXISTS offers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        candidate_id INTEGER REFERENCES candidates(id) ON DELETE CASCADE,
        position TEXT, department TEXT, salary TEXT, start_date TEXT,
        reports_to TEXT, benefits TEXT, status TEXT DEFAULT 'pending',
        created_at TEXT DEFAULT (datetime('now')))'''),
    ('''test_questions''', '''CREATE TABLE IF NOT EXISTS test_questions (
        id INTEGER PRIMARY KEY AUTOINCREMENT, category TEXT,
        type TEXT DEFAULT 'mcq', question TEXT NOT NULL, options TEXT,
        correct INTEGER, created_at TEXT DEFAULT (datetime('now')))'''),
    ('''test_submissions''', '''CREATE TABLE IF NOT EXISTS test_submissions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        candidate_id INTEGER REFERENCES candidates(id) ON DELETE CASCADE,
        answers TEXT, score INTEGER DEFAULT 0, duration INTEGER DEFAULT 0,
        submitted_at TEXT DEFAULT (datetime('now')))'''),
    ('''password_reset_tokens''', '''CREATE TABLE IF NOT EXISTS password_reset_tokens (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        token TEXT NOT NULL UNIQUE, expires_at TEXT NOT NULL,
        used INTEGER DEFAULT 0, created_at TEXT DEFAULT (datetime('now')))'''),
    ('''audit_log''', '''CREATE TABLE IF NOT EXISTS audit_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, username TEXT,
        action TEXT NOT NULL, entity_type TEXT, entity_id INTEGER,
        details TEXT, ip_address TEXT,
        created_at TEXT DEFAULT (datetime('now')))'''),
    ('''email_settings''', '''CREATE TABLE IF NOT EXISTS email_settings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        smtp_host TEXT DEFAULT 'smtp.gmail.com', smtp_port INTEGER DEFAULT 587,
        smtp_user TEXT DEFAULT '', smtp_pass TEXT DEFAULT '',
        from_name TEXT DEFAULT 'RecruitFlow HR', enabled INTEGER DEFAULT 0,
        updated_at TEXT DEFAULT (datetime('now')))'''),
    ('''email_templates''', '''CREATE TABLE IF NOT EXISTS email_templates (
        id INTEGER PRIMARY KEY AUTOINCREMENT, channel TEXT DEFAULT 'email',
        key TEXT UNIQUE NOT NULL, subject TEXT NOT NULL, body TEXT NOT NULL,
        variables TEXT DEFAULT '', updated_at TEXT DEFAULT (datetime('now')))'''),
    ('''reminder_settings''', '''CREATE TABLE IF NOT EXISTS reminder_settings (
        id INTEGER PRIMARY KEY AUTOINCREMENT, hr_email TEXT DEFAULT '',
        admin_email TEXT DEFAULT '', enabled INTEGER DEFAULT 0,
        days INTEGER DEFAULT 3, updated_at TEXT DEFAULT (datetime('now')))'''),
    ('''department_emails''', '''CREATE TABLE IF NOT EXISTS department_emails (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        department_id INTEGER UNIQUE NOT NULL REFERENCES departments(id) ON DELETE CASCADE,
        email TEXT DEFAULT '', updated_at TEXT DEFAULT (datetime('now')))'''),
    ('''interview_schedule''', '''CREATE TABLE IF NOT EXISTS interview_schedule (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        candidate_id INTEGER NOT NULL REFERENCES candidates(id) ON DELETE CASCADE,
        job_title TEXT DEFAULT '', stage TEXT NOT NULL,
        type TEXT NOT NULL DEFAULT 'online', date TEXT NOT NULL,
        time TEXT NOT NULL, duration INTEGER DEFAULT 60,
        meeting_link TEXT DEFAULT '', address TEXT DEFAULT '',
        dress_code TEXT DEFAULT '', notes TEXT DEFAULT '',
        status TEXT DEFAULT 'scheduled',
        created_at TEXT DEFAULT (datetime('now')))'''),
    ('''interview_attendees''', '''CREATE TABLE IF NOT EXISTS interview_attendees (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        interview_id INTEGER NOT NULL REFERENCES interview_schedule(id) ON DELETE CASCADE,
        name TEXT DEFAULT '', email TEXT NOT NULL, role TEXT DEFAULT 'hr',
        calendar_status TEXT DEFAULT 'pending')'''),
    ('''interview_defaults''', '''CREATE TABLE IF NOT EXISTS interview_defaults (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        office_address TEXT DEFAULT '', dress_code_notes TEXT DEFAULT '',
        default_meeting_platform TEXT DEFAULT '',
        updated_at TEXT DEFAULT (datetime('now')))'''),
    ('''teams_settings''', '''CREATE TABLE IF NOT EXISTS teams_settings (
        id INTEGER PRIMARY KEY AUTOINCREMENT, tenant_id TEXT DEFAULT '',
        client_id TEXT DEFAULT '', client_secret TEXT DEFAULT '',
        enabled INTEGER DEFAULT 0, updated_at TEXT DEFAULT (datetime('now')))'''),
    ('''twilio_settings''', '''CREATE TABLE IF NOT EXISTS twilio_settings (
        id INTEGER PRIMARY KEY AUTOINCREMENT, account_sid TEXT DEFAULT '',
        auth_token TEXT DEFAULT '', from_number TEXT DEFAULT '',
        enabled INTEGER DEFAULT 0, updated_at TEXT DEFAULT (datetime('now')))'''),
]

INDEXES = [
    "CREATE INDEX IF NOT EXISTS idx_reset_tokens_token ON password_reset_tokens(token)",
    "CREATE INDEX IF NOT EXISTS idx_audit_log_created_at ON audit_log(created_at)",
    "CREATE INDEX IF NOT EXISTS idx_audit_log_user_id ON audit_log(user_id)",
    "CREATE INDEX IF NOT EXISTS idx_audit_log_action ON audit_log(action)",
    "CREATE INDEX IF NOT EXISTS idx_history_candidate_id ON history(candidate_id)",
    "CREATE INDEX IF NOT EXISTS idx_history_created_at ON history(created_at)",
    "CREATE INDEX IF NOT EXISTS idx_notifications_candidate_id ON notifications(candidate_id)",
    "CREATE INDEX IF NOT EXISTS idx_notifications_sent ON notifications(sent)",
    "CREATE INDEX IF NOT EXISTS idx_notifications_created_at ON notifications(created_at)",
    "CREATE INDEX IF NOT EXISTS idx_notifications_email_sent ON notifications(email_sent)",
    "CREATE INDEX IF NOT EXISTS idx_scorecards_candidate_id ON scorecards(candidate_id)",
    "CREATE INDEX IF NOT EXISTS idx_scorecards_created_at ON scorecards(created_at)",
    "CREATE INDEX IF NOT EXISTS idx_offers_candidate_id ON offers(candidate_id)",
    "CREATE INDEX IF NOT EXISTS idx_offers_created_at ON offers(created_at)",
    "CREATE INDEX IF NOT EXISTS idx_offers_status ON offers(status)",
    "CREATE INDEX IF NOT EXISTS idx_test_submissions_candidate_id ON test_submissions(candidate_id)",
    "CREATE INDEX IF NOT EXISTS idx_test_questions_category ON test_questions(category)",
    "CREATE INDEX IF NOT EXISTS idx_candidates_stage ON candidates(stage)",
    "CREATE INDEX IF NOT EXISTS idx_candidates_email ON candidates(email)",
    "CREATE INDEX IF NOT EXISTS idx_candidates_job_title ON candidates(job_title)",
    "CREATE INDEX IF NOT EXISTS idx_candidates_created_at ON candidates(created_at)",
    "CREATE INDEX IF NOT EXISTS idx_candidates_source ON candidates(source)",
    "CREATE INDEX IF NOT EXISTS idx_candidates_technical ON candidates(technical)",
    "CREATE INDEX IF NOT EXISTS idx_candidates_test_done ON candidates(test_done)",
    "CREATE INDEX IF NOT EXISTS idx_jobs_title ON jobs(title)",
    "CREATE INDEX IF NOT EXISTS idx_jobs_created_at ON jobs(created_at)",
    "CREATE INDEX IF NOT EXISTS idx_users_username ON users(username)",
    "CREATE INDEX IF NOT EXISTS idx_users_active ON users(active)",
    "CREATE INDEX IF NOT EXISTS idx_users_role ON users(role)",
    "CREATE INDEX IF NOT EXISTS idx_users_department_id ON users(department_id)",
    "CREATE INDEX IF NOT EXISTS idx_candidates_phone ON candidates(phone)",
    "CREATE INDEX IF NOT EXISTS idx_candidates_job_id ON candidates(job_id)",
    "CREATE INDEX IF NOT EXISTS idx_candidates_department_id ON candidates(department_id)",
    "CREATE INDEX IF NOT EXISTS idx_jobs_department_id ON jobs(department_id)",
    "CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status)",
    "CREATE INDEX IF NOT EXISTS idx_history_stage ON history(stage)",
    "CREATE INDEX IF NOT EXISTS idx_notifications_interview_id ON notifications(interview_id)",
    "CREATE INDEX IF NOT EXISTS idx_scorecards_interview ON scorecards(interview)",
    "CREATE INDEX IF NOT EXISTS idx_scorecards_decision ON scorecards(decision)",
    "CREATE INDEX IF NOT EXISTS idx_interview_schedule_candidate_id ON interview_schedule(candidate_id)",
    "CREATE INDEX IF NOT EXISTS idx_interview_schedule_date ON interview_schedule(date)",
    "CREATE INDEX IF NOT EXISTS idx_interview_schedule_status ON interview_schedule(status)",
    "CREATE INDEX IF NOT EXISTS idx_interview_schedule_stage ON interview_schedule(stage)",
    "CREATE INDEX IF NOT EXISTS idx_interview_attendees_interview_id ON interview_attendees(interview_id)",
    "CREATE INDEX IF NOT EXISTS idx_interview_attendees_role ON interview_attendees(role)",
]


def upgrade() -> None:
    for _, sql in TABLES:
        op.execute(sql)
    for sql in INDEXES:
        op.execute(sql)


def downgrade() -> None:
    tables_in_order = [
        'teams_settings', 'interview_defaults', 'interview_attendees',
        'interview_schedule', 'department_emails', 'reminder_settings',
        'email_templates', 'email_settings', 'password_reset_tokens',
        'audit_log', 'test_submissions', 'test_questions', 'offers',
        'scorecards', 'notifications', 'history', 'candidates', 'jobs',
        'users', 'departments',
    ]
    for t in tables_in_order:
        op.execute(f"DROP TABLE IF EXISTS {t}")
