"""
RecruitFlow — Auth Module
Handles: login, logout, session, roles, user management, password change
"""
import hashlib, bcrypt, secrets, html, json as _json
from datetime import datetime, timedelta
from functools import wraps
from flask import Blueprint, request, session, g
from database import query, mutate, ok, err, audit_log

# Lockout settings for failed login attempts
MAX_FAILED_ATTEMPTS = 5
LOCKOUT_DURATION_MINUTES = 30

auth_bp = Blueprint('auth', __name__)

import re

def validate_password_strength(password: str) -> tuple[bool, str]:
    """Validate password strength. Returns (is_valid, error_message)"""
    if len(password) < 8:
        return False, 'كلمة المرور يجب أن تكون 8 أحرف على الأقل'
    if not re.search(r'[A-Z]', password):
        return False, 'يجب أن تحتوي على حرف كبير واحد على الأقل'
    if not re.search(r'[a-z]', password):
        return False, 'يجب أن تحتوي على حرف صغير واحد على الأقل'
    if not re.search(r'\d', password):
        return False, 'يجب أن تحتوي على رقم واحد على الأقل'
    if not re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
        return False, 'يجب أن تحتوي على رمز خاص واحد على الأقل'
    
    # Block common passwords
    COMMON_PASSWORDS = {'password', 'admin123', '12345678', 'qwerty123', 'letmein1'}
    if password.lower() in COMMON_PASSWORDS:
        return False, 'كلمة المرور شائعة جداً، اختر أخرى'
    
    return True, ''

def hash_pw(pw):
    """Hash a password using bcrypt (for new passwords)"""
    return bcrypt.hashpw(pw.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

def verify_password(pw, stored_hash):
    """Verify password. Returns (is_valid: bool, needs_upgrade: bool)."""
    if not stored_hash:
        return False, False
    # bcrypt hash
    if stored_hash.startswith('$2b$') or stored_hash.startswith('$2a$'):
        try:
            ok = bcrypt.checkpw(pw.encode('utf-8'), stored_hash.encode('utf-8'))
            return ok, False
        except Exception:
            return False, False
    # Legacy SHA256 hash (64 hex chars)
    if len(stored_hash) == 64 and all(c in '0123456789abcdef' for c in stored_hash):
        computed = hashlib.sha256(pw.encode()).hexdigest()
        ok = secrets.compare_digest(computed, stored_hash)
        return ok, ok  # needs_upgrade=True only if password matched
    # Unknown format
    return False, False

def get_current_user():
    # Check if already fetched in this request
    if hasattr(g, 'current_user'):
        return g.current_user

    uid = session.get('user_id')
    if not uid:
        return None

    user = query("SELECT * FROM users WHERE id=? AND active=1", (uid,), one=True)
    if not user:
        # user not found or inactive -> clear session
        session.clear()
        return None

    # Verify session version to detect password changes or forced logout
    stored_version = session.get('user_version')
    if stored_version is None or stored_version != user.get('session_version', 0):
        session.clear()
        return None

    # Session idle timeout: auto-logout after 24h of inactivity
    last_active = session.get('last_active')
    now_ts = datetime.utcnow().timestamp()
    if last_active and (now_ts - last_active) > 86400:
        session.clear()
        return None
    session['last_active'] = now_ts

    g.current_user = user  # Cache for remainder of request
    return user

def require_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not get_current_user():
            return err('Unauthorized', 401)
        return f(*args, **kwargs)
    return decorated

def require_role(*roles):
    """Allows access if user role is in the list. For admin, also checks user_type.
       'hr' role matches both admin users and hr user_type users unless 'admin' is explicitly required."""
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            u = get_current_user()
            if not u:
                return err('Unauthorized', 401)
            # Always allow admin
            if u['role'] == 'admin':
                return f(*args, **kwargs)
            # For other roles, check user_type or role
            if u['role'] not in roles and u.get('user_type', 'hr') not in roles:
                return err('Forbidden — insufficient permissions', 403)
            return f(*args, **kwargs)
        return decorated
    return decorator

def require_admin(f):
    """Admin-only access (role='admin')"""
    @wraps(f)
    def decorated(*args, **kwargs):
        u = get_current_user()
        if not u:
            return err('Unauthorized', 401)
        if u['role'] != 'admin':
            return err('Forbidden — admin only', 403)
        return f(*args, **kwargs)
    return decorated

def require_hr_or_manager(f):
    """HR full access, Manager with department scoping (handled in route)"""
    @wraps(f)
    def decorated(*args, **kwargs):
        u = get_current_user()
        if not u:
            return err('Unauthorized', 401)
        if u['role'] == 'admin' or u.get('user_type', 'hr') in ('hr', 'manager'):
            return f(*args, **kwargs)
        return err('Forbidden — insufficient permissions', 403)
    return decorated

def get_department_filter():
    """Returns (column, value) SQL condition for department-scoped access.
       For admin/hr: no filter. For manager: filter by user's department_id."""
    u = get_current_user()
    if not u:
        return None, None
    if u['role'] == 'admin' or u.get('user_type', 'hr') == 'hr':
        return None, None
    dept_id = u.get('department_id')
    if dept_id:
        return 'department_id', dept_id
    return None, None

def can_user_manage_stage(stage_key):
    u = get_current_user()
    if not u:
        return False
    if u['role'] == 'admin' or u.get('user_type', 'hr') == 'hr':
        return True
    try:
        stages = _json.loads(u.get('manage_stages', '[]'))
    except (_json.JSONDecodeError, TypeError):
        stages = []
    return stage_key in stages

def get_manage_stages():
    u = get_current_user()
    if not u:
        return []
    if u['role'] == 'admin' or u.get('user_type', 'hr') == 'hr':
        return None  # None = all stages
    try:
        return _json.loads(u.get('manage_stages', '[]'))
    except (_json.JSONDecodeError, TypeError):
        return []

# ── Routes ─────────────────────────────────────────────────
from extensions import limiter, csrf

@auth_bp.route('/api/auth/login', methods=['POST'])
@csrf.exempt
@limiter.limit("3 per minute")
def login():
    import logging
    log = logging.getLogger('recruitflow')
    d        = request.json or {}
    username = d.get('username', '').strip()
    password = d.get('password', '')

    # Find user by username only (not by password hash)
    u = query("SELECT * FROM users WHERE username=? AND active=1", (username,), one=True)
    if not u:
        # username not found: still return generic error (do not leak existence)
        log.warning(f"❌ Failed login: '{username}'")
        return err('Invalid username or password', 401)

    # Check lockout due to previous failed attempts
    now = datetime.utcnow()
    locked = False
    if u['failed_attempts'] >= MAX_FAILED_ATTEMPTS and u['last_failed_at']:
        try:
            last_failed = datetime.fromisoformat(u['last_failed_at'])
        except ValueError:
            # malformed date, treat as not locked
            last_failed = None
        if last_failed and (now - last_failed) < timedelta(minutes=LOCKOUT_DURATION_MINUTES):
            locked = True
    if locked:
        log.warning(f"🔒 Account locked: '{username}' (too many failed attempts)")
        return err('Account temporarily locked due to too many failed attempts. Try again later.', 429)

    is_valid, needs_upgrade = verify_password(password, u['password'])
    if not is_valid:
        failed_count = u.get('failed_attempts', 0) + 1
        mutate(
            "UPDATE users SET failed_attempts = failed_attempts + 1, last_failed_at = ? WHERE id=?",
            (now.isoformat(), u['id'])
        )
        
        import time
        if failed_count >= 3:
            delay = min(2 ** (failed_count - 2), 30)
            time.sleep(delay)
        
        log.warning(f"❌ Failed login: '{username}' (Attempt {failed_count})")
        return err('Invalid username or password', 401)

    # Password is valid: reset failed attempts
    if needs_upgrade:
        new_hash = hash_pw(password)
        mutate("UPDATE users SET password=? WHERE id=?", (new_hash, u['id']))
        u['password'] = new_hash  # Update local object for consistency

    # Reset failure counters and optionally increment session version on password change? Not needed here.
    mutate(
        "UPDATE users SET failed_attempts = 0, last_failed_at = NULL WHERE id=?",
        (u['id'],)
    )

    session['user_id'] = u['id']
    session['user_version'] = u.get('session_version', 0)  # store version at login
    session.permanent  = True
    ip = request.remote_addr or ''
    audit_log(u['id'], username, 'login', 'user', u['id'], ip_address=ip)
    log.info(f"✅ Login: {username} (role={u['role']}, id={u['id']})")
    try:
        stages = _json.loads(u.get('manage_stages', '[]'))
    except (_json.JSONDecodeError, TypeError):
        stages = []
    return ok({'id': u['id'], 'username': u['username'],
               'role': u['role'], 'name': u['name'], 'email': u['email'],
               'user_type': u.get('user_type', 'hr'),
               'department_id': u.get('department_id'),
               'manage_stages': stages})

@auth_bp.route('/api/auth/logout', methods=['POST'])
def logout():
    uid = session.get('user_id')
    audit_log(uid, None, 'logout', 'user', uid, ip_address=request.remote_addr or '')
    session.clear()
    return ok({'message': 'Logged out'})

@auth_bp.route('/api/auth/me', methods=['GET'])
def me():
    u = get_current_user()
    if not u: return err('Not logged in', 401)
    try:
        stages = _json.loads(u.get('manage_stages', '[]'))
    except (_json.JSONDecodeError, TypeError):
        stages = []
    return ok({'id': u['id'], 'username': u['username'],
               'role': u['role'], 'name': u['name'], 'email': u['email'],
               'user_type': u.get('user_type', 'hr'),
               'department_id': u.get('department_id'),
               'manage_stages': stages})

@auth_bp.route('/api/auth/users', methods=['GET'])
@require_admin
def get_users():
    rows = query("""
        SELECT id,username,role,user_type,department_id,name,email,active,manage_stages,created_at
        FROM users ORDER BY created_at DESC
    """)
    for r in rows:
        try:
            r['manage_stages'] = _json.loads(r.get('manage_stages', '[]'))
        except (_json.JSONDecodeError, TypeError):
            r['manage_stages'] = []
        if r.get('department_id'):
            dept = query("SELECT name FROM departments WHERE id=?", (r['department_id'],), one=True)
            r['department_name'] = dept['name'] if dept else None
        else:
            r['department_name'] = None
    return ok(rows)

@auth_bp.route('/api/auth/users/<int:uid>', methods=['PUT'])
@require_admin
def update_user(uid):
    d = request.json or {}
    existing = query("SELECT * FROM users WHERE id=?", (uid,), one=True)
    if not existing:
        return err('User not found', 404)

    fields = []
    params = []
    for col in ('name', 'email', 'user_type', 'department_id', 'manage_stages', 'active'):
        if col in d:
            val = d[col]
            if col == 'manage_stages' and isinstance(val, (list, tuple)):
                val = _json.dumps(val)
            fields.append(f"{col}=?")
            params.append(val)
    if 'password' in d and d['password']:
        is_strong, err_msg = validate_password_strength(d['password'])
        if not is_strong:
            return err(err_msg)
        fields.append("password=?")
        params.append(hash_pw(d['password']))

    if not fields:
        return ok({'message': 'No changes'})
    params.append(uid)
    mutate(f"UPDATE users SET {', '.join(fields)} WHERE id=?", params)
    audit_log(None, None, 'update_user', 'user', uid,
              ip_address=request.remote_addr or '')
    return ok({'message': 'User updated'})

@auth_bp.route('/api/auth/users/<int:uid>', methods=['DELETE'])
@require_admin
def delete_user(uid):
    existing = query("SELECT id, username FROM users WHERE id=?", (uid,), one=True)
    if not existing:
        return err('User not found', 404)
    if existing['username'] == 'admin':
        return err('Cannot delete the main admin user', 403)
    mutate("DELETE FROM users WHERE id=?", (uid,))
    audit_log(None, None, 'delete_user', 'user', uid,
              ip_address=request.remote_addr or '')
    return ok({'message': 'User deleted'})

@auth_bp.route('/api/auth/users', methods=['POST'])
@require_admin
def add_user():
    d = request.json or {}
    if not d.get('username') or not d.get('password'):
        return err('username and password required')

    is_strong, strength_error = validate_password_strength(d['password'])
    if not is_strong:
        return err(strength_error)

    manage_stages = _json.dumps(d.get('manage_stages', []))
    uid = mutate("""
        INSERT INTO users (username,password,role,name,email,user_type,department_id,manage_stages)
        VALUES (?,?,?,?,?,?,?,?)
    """, (d['username'], hash_pw(d['password']),
          d.get('role', 'hr'), d.get('name', ''), d.get('email', ''),
          d.get('user_type', 'hr'), d.get('department_id'), manage_stages))
    audit_log(None, None, 'create_user', 'user', uid,
              ip_address=request.remote_addr or '')
    return ok({'id': uid})

@auth_bp.route('/api/auth/change-password', methods=['POST'])
@limiter.limit("5 per minute")
@require_auth
def change_password():
    d   = request.json or {}
    u   = get_current_user()

    # Verify old password (handles both legacy SHA256 and bcrypt)
    is_valid, _ = verify_password(d.get('old_password', ''), u['password'])
    if not is_valid:
        return err('Current password is incorrect')

    new_password = d.get('new_password', '')
    is_strong, strength_error = validate_password_strength(new_password)
    if not is_strong:
        return err(strength_error)

    # Hash new password with bcrypt
    new_hash = hash_pw(new_password)
    # Increment session version to invalidate existing sessions (except current)
    new_version = (u.get('session_version', 0) + 1)
    mutate(
        "UPDATE users SET password=?, session_version=?, failed_attempts = 0, last_failed_at = NULL WHERE id=?",
        (new_hash, new_version, u['id'])
    )
    # Update local user object and session
    u['password'] = new_hash
    u['session_version'] = new_version
    session['user_version'] = new_version

    return ok({'message': 'Password updated successfully'})

@auth_bp.route('/api/auth/forgot-password', methods=['POST'])
@limiter.limit("3 per minute")
def forgot_password():
    """Generate a password reset token and send it via email."""
    d = request.json or {}
    email = d.get('email', '').strip().lower()
    if not email:
        return err('Email is required')

    user = query("SELECT * FROM users WHERE email=? AND active=1", (email,), one=True)
    if not user:
        return ok({'message': 'إذا كان البريد الإلكتروني مسجلاً، ستتلقى رابط إعادة تعيين كلمة المرور'})

    import secrets
    token = secrets.token_urlsafe(48)
    expires_at = (datetime.utcnow() + timedelta(hours=1)).isoformat()

    mutate("INSERT INTO password_reset_tokens (user_id, token, expires_at) VALUES (?,?,?)",
           (user['id'], token, expires_at))

    origin = request.headers.get('Origin', '')
    base_url = origin if origin else request.host_url.rstrip('/')
    reset_link = f"{base_url}/reset-password?token={token}"
    body = (f"مرحباً {html.escape(user['name'] or user['username'])},<br><br>"
            f"لقد تلقينا طلباً لإعادة تعيين كلمة المرور الخاصة بك.<br><br>"
            f"<a href='{html.escape(reset_link)}'>اضغط هنا لإعادة تعيين كلمة المرور</a><br><br>"
            f"الرابط صالح لمدة ساعة واحدة.<br>"
            f"إذا لم تطلب هذا، يمكنك تجاهل هذه الرسالة.")

    from modules.notifications import send_email_notification
    sent, _ = send_email_notification(email, user['name'] or user['username'],
                                       'إعادة تعيين كلمة المرور - RecruitFlow', body)
    audit_log(user['id'], user['username'], 'forgot_password', 'user', user['id'],
              ip_address=request.remote_addr or '')
    log = logging.getLogger('recruitflow')
    log.info(f"🔑 Password reset requested for {email} (sent={sent})")
    return ok({'message': 'إذا كان البريد الإلكتروني مسجلاً، ستتلقى رابط إعادة تعيين كلمة المرور'})

# ── Departments ─────────────────────────────────────────────
@auth_bp.route('/api/departments', methods=['GET'])
@require_hr_or_manager
def get_departments():
    return ok(query("SELECT id, name FROM departments ORDER BY name"))

# ── Reset Password ─────────────────────────────────────────
@auth_bp.route('/api/auth/reset-password', methods=['POST'])
@limiter.limit("5 per minute")
def reset_password():
    """Reset password using a valid token."""
    d = request.json or {}
    token = d.get('token', '').strip()
    new_password = d.get('password', '')

    if not token or not new_password:
        return err('Token and password are required')

    is_strong, strength_error = validate_password_strength(new_password)
    if not is_strong:
        return err(strength_error)

    row = query(
        "SELECT * FROM password_reset_tokens WHERE token=? AND used=0 AND expires_at > datetime('now')",
        (token,), one=True
    )
    if not row:
        return err('الرابط غير صالح أو منتهي الصلاحية', 400)

    user = query("SELECT * FROM users WHERE id=? AND active=1", (row['user_id'],), one=True)
    if not user:
        return err('User not found', 404)

    new_hash = hash_pw(new_password)
    new_version = (user.get('session_version', 0) + 1)
    mutate("UPDATE users SET password=?, session_version=? WHERE id=?",
           (new_hash, new_version, user['id']))
    mutate("UPDATE password_reset_tokens SET used=1 WHERE id=?", (row['id'],))

    audit_log(user['id'], user['username'], 'reset_password', 'user', user['id'],
              ip_address=request.remote_addr or '')
    log = logging.getLogger('recruitflow')
    log.info(f"🔑 Password reset completed for {user['username']}")
    return ok({'message': 'Password reset successfully'})
