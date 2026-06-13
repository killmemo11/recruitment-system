# RecruitFlow — AI Agent Development Prompt

## 🎯 مهمتك

أنت AI agent متخصص في تطوير تطبيقات Flask/Python. مهمتك تطوير نظام **RecruitFlow** — نظام إدارة التوظيف — وفق خطة التطوير المفصّلة أدناه. اقرأ كل شيء بعناية قبل أي تعديل، وطبّق التغييرات بالترتيب المحدد.

---

## 🗂️ هيكل المشروع الحالي

```
recruitflow/
├── app.py                    # نقطة الدخول الرئيسية — Flask app
├── database.py               # طبقة قاعدة البيانات — SQLite helpers
├── run.py                    # سكريبت التشغيل
├── celery_worker.py          # Celery للمهام غير المتزامنة
├── extensions.py             # Flask-Limiter
├── requirements.txt
├── startup.bat
├── modules/
│   ├── auth.py               # تسجيل الدخول، الأدوار، كلمة المرور
│   ├── candidates.py         # إدارة المرشحين + رفع CV
│   ├── jobs.py               # الوظائف + التقديم العام
│   ├── notifications.py      # البريد الإلكتروني + إعدادات SMTP
│   ├── analytics.py          # إحصاءات وتقارير
│   ├── tests.py              # أسئلة الاختبار + التقديم
│   └── dashboard.py          # Server-side rendering للـ dashboard
├── templates/
│   ├── login.html
│   ├── analytics.html
│   ├── settings.html
│   ├── candidate-portal.html
│   ├── notification-system.html
│   ├── layouts/base.html
│   └── dashboard/
│       ├── index.html
│       ├── pipeline.html
│       ├── candidates.html
│       ├── notifications.html
│       ├── tests.html
│       ├── offers.html
│       └── jobs.html
├── static/
│   ├── css/dashboard.css
│   └── js/
│       ├── api.js
│       ├── auth.js
│       ├── ui.js
│       ├── utils.js
│       └── dashboard.js
└── uploads/                  # CVs المرفوعة
```

---

## 🔐 المرحلة الأولى: إصلاحات الأمان الفورية
**الأولوية: قصوى — ابدأ هنا**
**المدة المتوقعة: أسبوعان**

---

### [SEC-1] تفعيل HTTPS وأمان الجلسات

**الملف:** `app.py`

**المشكلة:** `SESSION_COOKIE_SECURE = False` يعني الـ cookies تُرسل بدون تشفير.

**المطلوب:**
```python
# في app.py — استبدل الإعدادات الحالية بـ:

import os

IS_PRODUCTION = os.environ.get('FLASK_ENV') == 'production'

app.config['SESSION_COOKIE_SECURE'] = IS_PRODUCTION
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

# حدّث Talisman:
talisman = Talisman(
    app,
    content_security_policy=csp,
    force_https=IS_PRODUCTION,
    frame_options='DENY',
    session_cookie_secure=IS_PRODUCTION,
    session_cookie_http_only=True,
    session_cookie_samesite='Lax',
    strict_transport_security=IS_PRODUCTION,
    strict_transport_security_max_age=31536000,
)
```

**متغيرات البيئة المطلوبة في `.env`:**
```env
FLASK_ENV=production   # أو development
SECRET_KEY=<مفتاح عشوائي قوي — 64 حرف على الأقل>
```

---

### [SEC-2] التحقق من SECRET_KEY عند البدء

**الملف:** `app.py`

**المشكلة:** `startup.bat` يحتوي على المفتاح حرفياً في الكود.

**المطلوب — أضف هذا الكود مباشرة بعد تحميل المتغيرات:**
```python
# في app.py — بعد سطر import مباشرة
import os

secret_key = os.environ.get('SECRET_KEY')
if not secret_key:
    raise RuntimeError("SECRET_KEY environment variable must be set")

# في الإنتاج: امنع المفتاح الافتراضي المعروف
KNOWN_WEAK_KEYS = {
    "8087ea2cf09b6bc3c66d7f7cdb758762912b28bcbe6e9c552277018d9b82b4dd",
    "change-me", "secret", "dev-key", "test"
}
if os.environ.get('FLASK_ENV') == 'production' and secret_key in KNOWN_WEAK_KEYS:
    raise RuntimeError("Weak SECRET_KEY detected in production. Generate a new one.")

app.secret_key = secret_key
```

**احذف من `startup.bat`:**
```bat
# احذف هذا السطر:
set SECRET_KEY="8087ea2cf09b6bc3c66d7f7cdb758762912b28bcbe6e9c552277018d9b82b4dd"
```

**أضف بدلاً منه في `.env` (لا تضعه في الكود أبداً):**
```env
SECRET_KEY=<شغّل: python -c "import secrets; print(secrets.token_hex(32))">
```

---

### [SEC-3] سياسة كلمة مرور أقوى

**الملف:** `modules/auth.py`

**المشكلة:** الحد الأدنى 6 أحرف فقط، لا يوجد اشتراط تعقيد.

**المطلوب — استبدل دالة `change_password`:**
```python
import re

def validate_password_strength(password: str) -> tuple[bool, str]:
    """التحقق من قوة كلمة المرور. Returns (is_valid, error_message)"""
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
    
    # منع كلمات المرور الشائعة
    COMMON_PASSWORDS = {'password', 'admin123', '12345678', 'qwerty123', 'letmein1'}
    if password.lower() in COMMON_PASSWORDS:
        return False, 'كلمة المرور شائعة جداً، اختر أخرى'
    
    return True, ''

# في route change_password — استبدل التحقق الحالي:
@auth_bp.route('/api/auth/change-password', methods=['POST'])
@limiter.limit("5 per minute")
@require_auth
def change_password():
    d = request.json or {}
    u = get_current_user()

    is_valid, _ = verify_password(d.get('old_password', ''), u['password'])
    if not is_valid:
        return err('كلمة المرور الحالية غير صحيحة')

    new_password = d.get('new_password', '')
    
    # استخدم الدالة الجديدة بدلاً من len() فقط
    is_strong, strength_error = validate_password_strength(new_password)
    if not is_strong:
        return err(strength_error)

    new_hash = hash_pw(new_password)
    new_version = (u.get('session_version', 0) + 1)
    mutate(
        "UPDATE users SET password=?, session_version=?, failed_attempts=0, last_failed_at=NULL WHERE id=?",
        (new_hash, new_version, u['id'])
    )
    u['password'] = new_hash
    u['session_version'] = new_version
    session['user_version'] = new_version
    return ok({'message': 'تم تحديث كلمة المرور بنجاح'})
```

**أيضاً في `add_user`:**
```python
@auth_bp.route('/api/auth/users', methods=['POST'])
@require_role('admin')
def add_user():
    d = request.json or {}
    if not d.get('username') or not d.get('password'):
        return err('اسم المستخدم وكلمة المرور مطلوبان')
    
    # أضف هذا التحقق:
    is_strong, strength_error = validate_password_strength(d['password'])
    if not is_strong:
        return err(strength_error)
    
    uid = mutate(
        "INSERT INTO users (username,password,role,name,email) VALUES (?,?,?,?,?)",
        (d['username'], hash_pw(d['password']),
         d.get('role', 'hr'), d.get('name', ''), d.get('email', ''))
    )
    return ok({'id': uid})
```

---

### [SEC-4] التحقق الفعلي من نوع الملفات المرفوعة

**الملف:** `modules/candidates.py`

**المشكلة:** يتحقق من الامتداد فقط — ملف `virus.pdf` سيُقبل حتى لو كان تنفيذياً.

**أضف إلى `requirements.txt`:**
```
python-magic>=0.4.27
```

**على Windows أضف أيضاً:**
```
python-magic-bin>=0.4.14
```

**استبدل دالة `allowed_file` والـ `upload_cv` route:**
```python
import magic  # python-magic
import hashlib

ALLOWED_MIME_TYPES = {
    'application/pdf',
    'application/msword',
    'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
}
ALLOWED_EXT = {'pdf', 'doc', 'docx'}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB

def allowed_file(filename: str, file_bytes: bytes) -> tuple[bool, str]:
    """التحقق من نوع الملف بالمحتوى الفعلي وليس الامتداد فقط"""
    # تحقق من الامتداد
    if '.' not in filename:
        return False, 'الملف لا يحتوي على امتداد'
    
    ext = filename.rsplit('.', 1)[1].lower()
    if ext not in ALLOWED_EXT:
        return False, f'الامتداد .{ext} غير مسموح به. المسموح: {", ".join(ALLOWED_EXT)}'
    
    # تحقق من المحتوى الفعلي بـ python-magic
    try:
        mime = magic.from_buffer(file_bytes[:2048], mime=True)
        if mime not in ALLOWED_MIME_TYPES:
            return False, f'نوع الملف الفعلي ({mime}) غير مسموح به'
    except Exception:
        return False, 'تعذّر التحقق من نوع الملف'
    
    return True, ''

@candidates_bp.route('/api/upload/cv', methods=['POST'])
@require_auth  # أضف المصادقة — كانت مفقودة!
def upload_cv():
    if 'file' not in request.files:
        return err('لم يتم إرسال ملف')
    
    f = request.files['file']
    if not f.filename:
        return err('اسم الملف فارغ')
    
    # تحقق من الحجم أولاً
    file_bytes = f.read()
    if len(file_bytes) > MAX_FILE_SIZE:
        return err(f'حجم الملف يتجاوز الحد المسموح ({MAX_FILE_SIZE // 1024 // 1024}MB)')
    
    # تحقق من النوع
    is_valid, error_msg = allowed_file(f.filename, file_bytes)
    if not is_valid:
        return err(error_msg)
    
    # احفظ الملف باسم عشوائي آمن
    file_hash = hashlib.sha256(file_bytes).hexdigest()[:16]
    ext = f.filename.rsplit('.', 1)[1].lower()
    safe_name = f"{file_hash}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.{ext}"
    
    fpath = os.path.join(UPLOAD_FOLDER, safe_name)
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    
    with open(fpath, 'wb') as out:
        out.write(file_bytes)
    
    size_kb = len(file_bytes) // 1024
    return ok({
        'filename': f.filename,      # الاسم الأصلي للعرض
        'stored_as': safe_name,       # الاسم المخزّن
        'path': f'/uploads/{safe_name}',
        'size_kb': size_kb
    })
```

---

### [SEC-5] منع XSS في قوالب البريد الإلكتروني

**الملف:** `modules/notifications.py`

**المشكلة:** `body.replace('\n', '<br>')` لا يعمل HTML escaping — أي HTML في الرسالة سينفّذ.

**المطلوب:**
```python
from html import escape as html_escape

# في route send_notification — استبدل:
# قبل:
body_html = body.replace('\n', '<br>')

# بعد:
body_html = html_escape(body).replace('\n', '<br>')
```

**أيضاً في `send_email_notification_sync` — تأكد من escape محتوى المستخدم:**
```python
def build_email_html(body_html: str, from_name: str) -> str:
    """بناء قالب HTML للبريد بشكل آمن"""
    # body_html يجب أن يكون escaped مسبقاً قبل التمرير هنا
    return f"""
    <html><body style="font-family:Arial,sans-serif;max-width:600px;margin:0 auto;color:#333">
      <div style="background:#1a3a7a;padding:20px;text-align:center">
        <h2 style="color:#fff;margin:0">{html_escape(from_name)}</h2>
        <p style="color:rgba(255,255,255,.7);margin:4px 0;font-size:13px">Human Resources</p>
      </div>
      <div style="padding:28px;background:#fff;line-height:1.7">{body_html}</div>
      <div style="background:#f7f8fc;padding:14px;text-align:center;font-size:11px;color:#888">
        This email was sent by {html_escape(from_name)} HR System.
      </div>
    </body></html>"""
```

---

### [SEC-6] تشديد Rate Limiting مع Progressive Delays

**الملف:** `modules/auth.py`

**المشكلة:** 5 محاولات/دقيقة = 300 محاولة/ساعة وهذا يسمح بـ brute force.

**المطلوب:**
```python
from datetime import datetime, timedelta
import time

# استبدل الثوابت الحالية:
MAX_FAILED_ATTEMPTS = 5   # بدلاً من 10
LOCKOUT_DURATION_MINUTES = 30  # بدلاً من 15

# غيّر الـ decorator من 5 إلى 3:
@auth_bp.route('/api/auth/login', methods=['POST'])
@limiter.limit("3 per minute")   # كان 5
def login():
    # ... باقي الكود

# أضف Progressive delay في منطق التحقق — بعد فشل التحقق من كلمة المرور:
    if not is_valid:
        failed_count = u.get('failed_attempts', 0) + 1
        mutate(
            "UPDATE users SET failed_attempts=failed_attempts+1, last_failed_at=? WHERE id=?",
            (now.isoformat(), u['id'])
        )
        
        # Progressive delay: كل محاولة فاشلة تزيد الانتظار
        if failed_count >= 3:
            delay = min(2 ** (failed_count - 2), 30)  # 2s, 4s, 8s, 16s, 30s max
            time.sleep(delay)
        
        log.warning(f"❌ فشل الدخول: '{username}' (محاولة {failed_count})")
        return err('اسم المستخدم أو كلمة المرور غير صحيحة', 401)
```

---

### [SEC-7] إضافة CSRF Protection

**أضف إلى `requirements.txt`:**
```
Flask-WTF>=1.2.0
```

**أضف إلى `app.py`:**
```python
from flask_wtf.csrf import CSRFProtect

csrf = CSRFProtect()
csrf.init_app(app)

# استثنِ الـ API endpoints التي تستخدم JSON فقط
# في كل Blueprint أضف:
# @csrf.exempt  — للـ public endpoints فقط (apply, track, questions)
```

**في `templates/login.html` و `templates/settings.html` أضف:**
```html
<meta name="csrf-token" content="{{ csrf_token() }}">
```

**في `static/js/api.js` — أضف CSRF token للـ requests:**
```javascript
async function apiFetch(method, path, body) {
  const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content;
  const opts = {
    method,
    credentials: 'same-origin',
    headers: {
      'Content-Type': 'application/json',
      ...(csrfToken && method !== 'GET' ? { 'X-CSRFToken': csrfToken } : {})
    },
  };
  // ... باقي الكود
}
```

---

## ⚡ المرحلة الثانية: تحسين الأداء والبنية التحتية
**المدة المتوقعة: 3–4 أسابيع**

---

### [PERF-1] إصلاح Bug في MCQ Questions Cache

**الملف:** `modules/tests.py`

**المشكلة الخطيرة:** المتغير `_mcq_questions_cache` يتم overwrite بمتغير محلي داخل الدالة — الـ cache لا يعمل أبداً.

**المطلوب — استبدل الدالة بالكامل:**
```python
import time
import threading

# Cache thread-safe
_cache_lock = threading.Lock()
_mcq_questions_cache = {'data': None, 'timestamp': 0}
MCQ_QUESTIONS_CACHE_TTL = 300  # 5 دقائق

def get_mcq_questions():
    """جلب أسئلة MCQ مع caching صحيح thread-safe"""
    global _mcq_questions_cache  # مطلوب لتعديل المتغير العالمي
    
    now = time.time()
    with _cache_lock:
        if (_mcq_questions_cache['data'] is None or 
                now - _mcq_questions_cache['timestamp'] > MCQ_QUESTIONS_CACHE_TTL):
            rows = query("SELECT * FROM test_questions WHERE type='mcq' ORDER BY id")
            _mcq_questions_cache = {'data': rows, 'timestamp': now}
        return _mcq_questions_cache['data']

def invalidate_mcq_cache():
    """إبطال الـ cache عند التعديل"""
    global _mcq_questions_cache
    with _cache_lock:
        _mcq_questions_cache = {'data': None, 'timestamp': 0}

# في add_question و delete_question — استخدم الدالة الجديدة بدلاً من:
# global _mcq_questions_cache
# _mcq_questions_cache = {'data': None, 'timestamp': 0}
# استبدل بـ:
# invalidate_mcq_cache()
```

---

### [PERF-2] إضافة Database Indexes المفقودة

**الملف:** `database.py`

**أضف هذه الـ indexes في SCHEMA بعد تعريف الجداول:**
```sql
-- indexes موجودة بالفعل لكن تأكد من إضافة هذه:
CREATE INDEX IF NOT EXISTS idx_users_username ON users(username);
CREATE INDEX IF NOT EXISTS idx_users_active ON users(active);
CREATE INDEX IF NOT EXISTS idx_candidates_technical ON candidates(technical);
CREATE INDEX IF NOT EXISTS idx_candidates_test_done ON candidates(test_done);
CREATE INDEX IF NOT EXISTS idx_notifications_email_sent ON notifications(email_sent);
CREATE INDEX IF NOT EXISTS idx_offers_status ON offers(status);
```

---

### [PERF-3] إضافة Email Config Validation

**الملف:** `modules/notifications.py`

**المشكلة:** لا يوجد تحقق من صحة إعدادات البريد قبل المحاولة.

**المطلوب:**
```python
def validate_email_config(cfg: dict) -> tuple[bool, str]:
    """التحقق من صحة إعدادات البريد"""
    if not cfg:
        return False, 'البريد الإلكتروني غير مُفعّل'
    if not cfg.get('smtp_host'):
        return False, 'SMTP Host مطلوب'
    if not cfg.get('smtp_user') or '@' not in cfg.get('smtp_user', ''):
        return False, 'بريد SMTP غير صالح'
    if not cfg.get('smtp_pass'):
        return False, 'كلمة مرور SMTP مطلوبة'
    port = cfg.get('smtp_port', 0)
    if port not in [25, 465, 587, 2525]:
        return False, f'منفذ SMTP {port} غير معتاد (المعتاد: 587)'
    return True, ''

# في route save_email_settings — أضف التحقق:
@notifications_bp.route('/api/settings/email', methods=['POST'])
@require_role('admin', 'hr')
def save_email_settings():
    d = request.json or {}
    
    # تحقق من الإعدادات قبل الحفظ
    if d.get('enabled'):
        is_valid, error = validate_email_config(d)
        if not is_valid:
            return err(f'إعدادات البريد غير مكتملة: {error}')
    
    mutate("""UPDATE email_settings
              SET smtp_host=?, smtp_port=?, smtp_user=?, smtp_pass=?,
                  from_name=?, enabled=?, updated_at=datetime('now')
              WHERE id=1""",
           (d.get('smtp_host', 'smtp.gmail.com'), int(d.get('smtp_port', 587)),
            d.get('smtp_user', ''), d.get('smtp_pass', ''),
            d.get('from_name', 'RecruitFlow HR'), 1 if d.get('enabled') else 0))
    
    global _email_config_cache
    _email_config_cache = {'data': None, 'timestamp': 0}
    return ok({'message': 'تم حفظ إعدادات البريد'})
```

---

### [INFRA-1] إضافة Health Check Endpoints

**الملف:** `app.py`

**أضف هذه الـ routes:**
```python
from datetime import datetime

@app.route('/health')
def health():
    """Health check للـ load balancers والمراقبة"""
    try:
        db = get_db()
        db.execute('SELECT 1')
        
        return jsonify({
            'status': 'healthy',
            'timestamp': datetime.utcnow().isoformat(),
            'version': '1.0.0',
            'services': {
                'database': 'ok',
            }
        }), 200
    except Exception as e:
        return jsonify({
            'status': 'unhealthy',
            'error': str(e),
            'timestamp': datetime.utcnow().isoformat()
        }), 503

@app.route('/ready')
def ready():
    """Readiness check للـ Kubernetes"""
    try:
        db = get_db()
        # تحقق من وجود الجداول الأساسية
        tables = ['users', 'candidates', 'jobs']
        for table in tables:
            result = db.execute(
                f"SELECT name FROM sqlite_master WHERE type='table' AND name=?",
                (table,)
            ).fetchone()
            if not result:
                return jsonify({'status': 'not ready', 'missing_table': table}), 503
        
        return jsonify({'status': 'ready'}), 200
    except Exception as e:
        return jsonify({'status': 'not ready', 'error': str(e)}), 503
```

---

### [INFRA-2] إضافة Global Error Handler

**الملف:** `app.py`

**أضف بعد تسجيل الـ Blueprints:**
```python
from flask import jsonify
import traceback

@app.errorhandler(404)
def not_found(e):
    if request.path.startswith('/api/'):
        return jsonify({'success': False, 'error': 'المسار غير موجود'}), 404
    return render_template('login.html'), 404

@app.errorhandler(405)
def method_not_allowed(e):
    return jsonify({'success': False, 'error': 'الطريقة غير مسموحة'}), 405

@app.errorhandler(429)
def rate_limit_exceeded(e):
    return jsonify({'success': False, 'error': 'تجاوزت الحد المسموح — حاول لاحقاً'}), 429

@app.errorhandler(500)
def internal_error(e):
    # سجّل التفاصيل في الـ server فقط
    log.error(f"Internal error: {traceback.format_exc()}")
    if request.path.startswith('/api/'):
        return jsonify({'success': False, 'error': 'حدث خطأ داخلي'}), 500
    return render_template('login.html'), 500

@app.errorhandler(Exception)
def handle_exception(e):
    log.error(f"Unhandled exception: {traceback.format_exc()}")
    if request.path.startswith('/api/'):
        return jsonify({'success': False, 'error': 'حدث خطأ غير متوقع'}), 500
    raise e
```

---

### [INFRA-3] Dockerfile وdocker-compose

**أنشئ ملف `Dockerfile`:**
```dockerfile
FROM python:3.11-slim AS base

WORKDIR /app

RUN apt-get update && apt-get install -y \
    gcc \
    libmagic1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

FROM base AS production

COPY . .

RUN adduser --disabled-password --gecos '' appuser \
    && chown -R appuser:appuser /app \
    && mkdir -p /app/uploads && chown appuser:appuser /app/uploads

USER appuser

EXPOSE 5000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:5000/health')"

CMD ["gunicorn", \
     "--bind", "0.0.0.0:5000", \
     "--workers", "4", \
     "--worker-class", "sync", \
     "--timeout", "30", \
     "--max-requests", "1000", \
     "--max-requests-jitter", "50", \
     "--access-logfile", "-", \
     "--error-logfile", "-", \
     "app:app"]
```

**أنشئ ملف `docker-compose.yml`:**
```yaml
version: '3.9'

services:
  web:
    build: .
    ports:
      - "5000:5000"
    env_file:
      - .env
    environment:
      - FLASK_ENV=production
    depends_on:
      - redis
    volumes:
      - uploads_data:/app/uploads
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:5000/health')"]
      interval: 30s
      timeout: 5s
      retries: 3

  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"
    volumes:
      - redis_data:/data
    command: redis-server --appendonly yes --requirepass ${REDIS_PASSWORD:-changeme}
    restart: unless-stopped

  worker:
    build: .
    env_file:
      - .env
    depends_on:
      - redis
    volumes:
      - uploads_data:/app/uploads
    command: celery -A celery_worker.celery worker --loglevel=info --concurrency=2
    restart: unless-stopped

volumes:
  redis_data:
  uploads_data:
```

**أنشئ ملف `.env.example`:**
```env
# ==========================================
# RecruitFlow — Environment Configuration
# انسخ هذا الملف إلى .env وعدّل القيم
# ==========================================

# Application
FLASK_ENV=production
SECRET_KEY=CHANGE_ME_generate_with_python_secrets_token_hex_32

# Redis (Celery)
REDIS_URL=redis://:changeme@redis:6379/0
REDIS_PASSWORD=changeme

# Email (SMTP)
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your-email@gmail.com
SMTP_PASS=your-app-password
FROM_NAME=RecruitFlow HR

# Database (للمستقبل عند الانتقال لـ PostgreSQL)
# DATABASE_URL=postgresql://user:password@db:5432/recruitflow
```

**أضف إلى `requirements.txt`:**
```
gunicorn>=21.2.0
python-magic>=0.4.27
Flask-WTF>=1.2.0
```

---

## 🚀 المرحلة الثالثة: ميزات جديدة وتحسين تجربة المستخدم
**المدة المتوقعة: 3–4 أسابيع**

---

### [FEAT-1] Real-Time Notifications بـ WebSocket

**أضف إلى `requirements.txt`:**
```
Flask-SocketIO>=5.3.6
```

**أضف إلى `app.py`:**
```python
from flask_socketio import SocketIO, emit, join_room

socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

@socketio.on('connect')
def handle_connect():
    user = get_current_user()
    if user:
        join_room(f"user_{user['id']}")
        emit('connected', {'user_id': user['id']})

def notify_candidate_update(candidate_id: int, stage: str, candidate_name: str):
    """إرسال إشعار real-time عند تحديث مرحلة المرشح"""
    socketio.emit('candidate_updated', {
        'candidate_id': candidate_id,
        'stage': stage,
        'name': candidate_name,
        'timestamp': datetime.utcnow().isoformat()
    }, room='hr_team')  # أرسل لجميع HR

# في modules/candidates.py — route move_candidate — أضف في النهاية:
# notify_candidate_update(cid, stage, c['name'])
```

**في `static/js/dashboard.js` — أضف WebSocket client:**
```javascript
// أضف في دالة boot() بعد التحقق من المستخدم:
if (typeof io !== 'undefined') {
  const socket = io();
  socket.on('candidate_updated', (data) => {
    showToast(`🔄 ${data.name} انتقل إلى ${data.stage}`, 'info');
    // تحديث الـ UI بدون reload كامل
    setTimeout(() => location.reload(), 2000);
  });
}
```

**في `templates/layouts/base.html` — أضف قبل `</body>`:**
```html
<script src="https://cdnjs.cloudflare.com/ajax/libs/socket.io/4.6.0/socket.io.min.js"></script>
```

---

### [FEAT-2] Pipeline Drag & Drop

**في `templates/dashboard/pipeline.html` — أضف:**
```html
{% block scripts %}
<script src="https://cdnjs.cloudflare.com/ajax/libs/Sortable/1.15.0/Sortable.min.js"></script>
<script>
document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('.stage-body').forEach(container => {
    new Sortable(container, {
      group: 'pipeline',      // السماح بالنقل بين الأعمدة
      animation: 150,
      ghostClass: 'dragging',
      onEnd: async (evt) => {
        const cardEl = evt.item;
        const candidateId = parseInt(cardEl.dataset.candidateId);
        const newStageEl  = evt.to.closest('.stage-col');
        const newStage    = newStageEl.dataset.stageId;
        
        if (!candidateId || !newStage) return;
        
        try {
          await CandidatesAPI.move(candidateId, newStage, `نُقل بالسحب والإفلات إلى ${newStage}`);
          showToast(`✅ تم النقل إلى ${newStage}`, 'success');
          
          // تحديث العداد في رأس كل عمود
          updateStageCounters();
        } catch(e) {
          showToast(`❌ فشل النقل: ${e.message}`, 'error');
          // إرجاع الـ card لمكانه
          evt.from.insertBefore(cardEl, evt.from.children[evt.oldIndex]);
        }
      }
    });
  });
});

function updateStageCounters() {
  document.querySelectorAll('.stage-col').forEach(col => {
    const count = col.querySelectorAll('.candidate-card').length;
    col.querySelector('.stage-num').textContent = count;
  });
}
</script>
{% endblock %}
```

**عدّل `templates/dashboard/pipeline.html` — أضف `data-` attributes:**
```html
{# في stage-col — أضف data-stage-id #}
<div class="stage-col" data-stage-id="{{ s.id }}">

{# في candidate-card — أضف data-candidate-id #}
<div class="candidate-card" data-candidate-id="{{ c.id }}" onclick="openCandidate({{ c.id }})">
```

---

### [FEAT-3] تقرير PDF قابل للتنزيل

**أضف إلى `requirements.txt`:**
```
reportlab>=4.0.7
```

**أضف route جديد في `modules/analytics.py`:**
```python
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from flask import Response
import io

@analytics_bp.route('/api/analytics/export/pdf', methods=['GET'])
@require_auth
def export_analytics_pdf():
    """تصدير تقرير Analytics كـ PDF"""
    # جمع البيانات
    total    = query("SELECT COUNT(*) c FROM candidates", one=True)['c']
    hired    = query("SELECT COUNT(*) c FROM candidates WHERE stage='offer'", one=True)['c']
    by_stage = query("SELECT stage, COUNT(*) n FROM candidates GROUP BY stage ORDER BY n DESC")
    by_source= query("SELECT source, COUNT(*) n FROM candidates GROUP BY source ORDER BY n DESC")
    top_jobs = query("""
        SELECT job_title, COUNT(*) applied,
               SUM(CASE WHEN stage='offer' THEN 1 ELSE 0 END) hired
        FROM candidates GROUP BY job_title ORDER BY applied DESC LIMIT 10
    """)
    
    # بناء PDF
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=30, leftMargin=30,
                            topMargin=30, bottomMargin=30)
    styles = getSampleStyleSheet()
    story  = []
    
    # العنوان
    story.append(Paragraph("RecruitFlow — تقرير Analytics", styles['Title']))
    story.append(Paragraph(f"تاريخ التقرير: {datetime.now().strftime('%Y-%m-%d %H:%M')}", styles['Normal']))
    story.append(Spacer(1, 20))
    
    # ملخص KPIs
    story.append(Paragraph("الملخص التنفيذي", styles['Heading2']))
    kpi_data = [
        ['المؤشر', 'القيمة'],
        ['إجمالي المتقدمين', str(total)],
        ['في مرحلة العرض', str(hired)],
        ['معدل التحويل', f"{round(hired/total*100, 1) if total else 0}%"],
    ]
    kpi_table = Table(kpi_data, colWidths=[250, 250])
    kpi_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1a3a7a')),
        ('TEXTCOLOR', (0,0), (-1,0), colors.white),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#f7f8fc')]),
        ('GRID', (0,0), (-1,-1), 0.5, colors.grey),
    ]))
    story.append(kpi_table)
    story.append(Spacer(1, 20))
    
    # جدول المراحل
    story.append(Paragraph("توزيع المرشحين حسب المرحلة", styles['Heading2']))
    stage_labels = {'applied':'متقدم','phone':'مقابلة هاتفية','first':'مقابلة أولى',
                   'second':'مقابلة ثانية','third':'مقابلة نهائية','offer':'عرض عمل','rejected':'مرفوض'}
    stage_data = [['المرحلة', 'العدد', 'النسبة']]
    for s in by_stage:
        pct = round(s['n']/total*100, 1) if total else 0
        stage_data.append([stage_labels.get(s['stage'], s['stage']), str(s['n']), f"{pct}%"])
    
    stage_table = Table(stage_data, colWidths=[200, 150, 150])
    stage_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1a3a7a')),
        ('TEXTCOLOR', (0,0), (-1,0), colors.white),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#f0f2f8')]),
        ('GRID', (0,0), (-1,-1), 0.5, colors.grey),
    ]))
    story.append(stage_table)
    
    doc.build(story)
    buffer.seek(0)
    
    filename = f"recruitflow_analytics_{datetime.now().strftime('%Y%m%d')}.pdf"
    return Response(
        buffer.getvalue(),
        mimetype='application/pdf',
        headers={'Content-Disposition': f'attachment;filename={filename}'}
    )
```

**في `templates/analytics.html` — أضف زر التصدير:**
```javascript
// أضف في topbar:
// <button class="btn btn-ghost btn-sm" onclick="exportPDF()">⬇ PDF</button>

function exportPDF() {
  window.location.href = '/api/analytics/export/pdf';
}
```

---

### [FEAT-4] النسخ الاحتياطي التلقائي

**أنشئ ملف `modules/backup.py`:**
```python
"""
RecruitFlow — Backup Module
نسخ احتياطي تلقائي لقاعدة البيانات
"""
import os
import shutil
import gzip
from datetime import datetime
from celery_worker import celery
from database import DB_PATH
import logging

log = logging.getLogger('recruitflow')

BACKUP_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'backups')

@celery.task
def create_backup():
    """إنشاء نسخة احتياطية مضغوطة من قاعدة البيانات"""
    os.makedirs(BACKUP_DIR, exist_ok=True)
    
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    backup_name = f"recruits_backup_{timestamp}.db.gz"
    backup_path = os.path.join(BACKUP_DIR, backup_name)
    
    try:
        # نسخ احتياطي SQLite آمن
        with open(DB_PATH, 'rb') as f_in:
            with gzip.open(backup_path, 'wb') as f_out:
                shutil.copyfileobj(f_in, f_out)
        
        size_kb = os.path.getsize(backup_path) // 1024
        log.info(f"✅ نسخة احتياطية: {backup_name} ({size_kb}KB)")
        
        # احتفظ فقط بآخر 30 نسخة
        cleanup_old_backups(keep=30)
        
        return {'success': True, 'file': backup_name, 'size_kb': size_kb}
    except Exception as e:
        log.error(f"❌ فشل النسخ الاحتياطي: {e}")
        return {'success': False, 'error': str(e)}

def cleanup_old_backups(keep: int = 30):
    """حذف النسخ القديمة"""
    try:
        backups = sorted([
            f for f in os.listdir(BACKUP_DIR)
            if f.startswith('recruits_backup_') and f.endswith('.gz')
        ])
        if len(backups) > keep:
            for old in backups[:-keep]:
                os.remove(os.path.join(BACKUP_DIR, old))
                log.info(f"🗑 حُذفت نسخة قديمة: {old}")
    except Exception as e:
        log.warning(f"تحذير cleanup: {e}")

# جدولة يومية — أضف في celery_worker.py:
# from celery.schedules import crontab
# celery.conf.beat_schedule = {
#     'daily-backup': {
#         'task': 'modules.backup.create_backup',
#         'schedule': crontab(hour=2, minute=0),  # كل يوم 2 صباحاً
#     },
# }
```

**أضف route للنسخ الاحتياطي اليدوي في `modules/analytics.py`:**
```python
from flask import Blueprint
from modules.auth import require_role

@analytics_bp.route('/api/backup/create', methods=['POST'])
@require_role('admin')
def manual_backup():
    """إنشاء نسخة احتياطية يدوية"""
    try:
        from modules.backup import create_backup
        result = create_backup()
        if result.get('success'):
            return ok(result)
        return err(result.get('error', 'فشل النسخ الاحتياطي'))
    except Exception as e:
        return err(str(e))
```

---

## 📋 قائمة التحقق للـ Agent

بعد تطبيق كل تغيير، تحقق من:

### المرحلة الأولى — الأمان:
- [ ] `SESSION_COOKIE_SECURE` يعتمد على `FLASK_ENV`
- [ ] التحقق من `SECRET_KEY` عند البدء يعمل
- [ ] رفع ملف بامتداد `.exe` يُرفض
- [ ] رفع ملف `test.pdf` حقيقي يُقبل
- [ ] تغيير كلمة مرور بأقل من 8 أحرف يُرفض
- [ ] كلمة مرور بدون رمز خاص تُرفض
- [ ] HTML في رسالة الإشعار يُعرض كنص لا كـ HTML
- [ ] `GET /api/auth/login` يُرجع 429 بعد 3 محاولات/دقيقة

### المرحلة الثانية — الأداء:
- [ ] `get_mcq_questions()` تعيد نفس النتيجة في المحاولة الثانية (cache يعمل)
- [ ] `GET /health` يُرجع `200 {"status": "healthy"}`
- [ ] `GET /ready` يُرجع `200 {"status": "ready"}`
- [ ] `GET /nonexistent` يُرجع JSON للـ API paths
- [ ] حفظ إعدادات بريد بدون smtp_user يُرجع خطأ واضح
- [ ] `docker-compose up` يشغّل التطبيق

### المرحلة الثالثة — الميزات:
- [ ] Pipeline يدعم السحب والإفلات بين الأعمدة
- [ ] تحريك مرشح بالسحب يحدّث قاعدة البيانات
- [ ] `GET /api/analytics/export/pdf` يُنزّل ملف PDF
- [ ] النسخة الاحتياطية تُنشئ ملف `.db.gz`

---

## ⚠️ تحذيرات مهمة للـ Agent

1. **لا تعدّل SCHEMA الجداول** بدون إضافة migration — هذا سيمحو البيانات.
2. **لا تحذف** `session_version` من `users` — يستخدمه نظام الأمان.
3. **الـ Blueprint registration** في `app.py` يجب أن يبقى كما هو — فقط أضف blueprints جديدة.
4. **`database.py`** — لا تغيّر `query()` و `mutate()` — كل الكود يعتمد عليهما.
5. **`static/js/api.js`** — أي تغيير في signature `apiFetch` سيكسر كل الـ pages.
6. **اختبر كل تغيير** على نسخة development قبل production.
7. **النسخ الاحتياطي أولاً** — قبل أي تعديل على الكود، انسخ `recruits.db`.

---

## 🔧 أوامر التشغيل

```bash
# تشغيل عادي (development)
python run.py

# تشغيل بـ Docker
docker-compose up --build

# تشغيل Celery worker منفصل
celery -A celery_worker.celery worker --loglevel=info

# تشغيل Celery beat (للمهام المجدولة)
celery -A celery_worker.celery beat --loglevel=info

# اختبار health check
curl http://localhost:5000/health

# تشغيل بـ Gunicorn مباشرة
gunicorn --bind 0.0.0.0:5000 --workers 4 app:app
```

---

## 📦 requirements.txt النهائي

```
flask>=3.0.0
flask-cors>=4.0.0
bcrypt>=4.0.0
Flask-Limiter>=3.5.0
flask-compress>=1.14
celery>=5.4.0
redis>=5.0.0
Flask-Talisman>=1.0.0
Flask-SocketIO>=5.3.6
Flask-WTF>=1.2.0
python-magic>=0.4.27
gunicorn>=21.2.0
reportlab>=4.0.7
python-dotenv>=1.0.0
```

---

*هذا الـ prompt يغطي التحليل الكامل للكود الحالي وخطة تطوير RecruitFlow على ٣ مراحل.*
*آخر تحديث: بناءً على تحليل الكود المقدَّم في الجلسة.*
