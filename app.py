"""
RecruitFlow — Main Application Entry Point
"""
import logging, time, os
from dotenv import load_dotenv
load_dotenv()

from datetime import timedelta, datetime
from flask import Flask, request, session, g, send_from_directory, render_template, jsonify
from flask_cors import CORS
from flask_compress import Compress
from flask_talisman import Talisman
from flask_wtf.csrf import CSRFProtect

logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(message)s', datefmt='%H:%M:%S')
log = logging.getLogger('recruitflow')

app = Flask(__name__, static_folder='static')

# Initialize CSRF Protection from extensions
from extensions import csrf
csrf.init_app(app)

# Initialize Flask-Talisman for security headers
csp = {
    'default-src': '\'self\'',
    'style-src': ['\'self\'', '\'unsafe-inline\'', 'https://fonts.googleapis.com'],
    'script-src': ['\'self\'', '\'unsafe-inline\'', 'https://cdnjs.cloudflare.com'],
    'img-src': ['\'self\'', 'data:', 'https:'],
    'font-src': ['\'self\'', 'https://fonts.gstatic.com'],
    'connect-src': ['\'self\'', 'https://cdnjs.cloudflare.com', 'wss:'],
}

IS_PRODUCTION = os.environ.get('FLASK_ENV') == 'production'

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

# ── Session config — CRITICAL ──────────────────────────────
secret_key = os.environ.get('SECRET_KEY')
if not secret_key:
    raise RuntimeError("SECRET_KEY environment variable must be set")

KNOWN_WEAK_KEYS = {
    "8087ea2cf09b6bc3c66d7f7cdb758762912b28bcbe6e9c552277018d9b82b4dd",
    "change-me", "secret", "dev-key", "test"
}
if IS_PRODUCTION and secret_key in KNOWN_WEAK_KEYS:
    raise RuntimeError("Weak SECRET_KEY detected in production. Generate a new one.")

app.secret_key = secret_key
app.config['SESSION_COOKIE_NAME']         = 'rf_session'
app.config['SESSION_COOKIE_SAMESITE']     = 'Lax'
app.config['SESSION_COOKIE_HTTPONLY']     = True
app.config['SESSION_COOKIE_SECURE']       = IS_PRODUCTION
app.config['SESSION_COOKIE_PATH']         = '/'
app.config['PERMANENT_SESSION_LIFETIME']  = timedelta(days=7)
app.config['SESSION_REFRESH_EACH_REQUEST']= True

Compress(app)

# ── Celery (optional — works without Redis) ────────────────
try:
    from celery_worker import celery
    celery.conf.update(app.config)
    class ContextTask(celery.Task):
        def __call__(self, *args, **kwargs):
            with app.app_context():
                return self.run(*args, **kwargs)
    celery.Task = ContextTask
    app.celery  = celery
    log.info("Celery configured")
except Exception as e:
    log.warning(f"Celery unavailable ({e}) — emails run synchronously")

# ── CORS ───────────────────────────────────────────────────
ALLOWED_ORIGINS = os.environ.get('ALLOWED_ORIGINS', 'http://localhost:5000,http://127.0.0.1:5000,http://localhost:4200,http://127.0.0.1:4200').split(',')
CORS(app,
     supports_credentials=True,
     origins=ALLOWED_ORIGINS,
     allow_headers=['Content-Type', 'Cache-Control', 'X-CSRFToken', 'Authorization'],
     expose_headers=['Set-Cookie'],
     methods=['GET', 'POST', 'PUT', 'DELETE', 'OPTIONS'])

# ── Rate limiter & SocketIO ────────────────────────────────
from extensions import limiter, socketio
limiter.init_app(app)
socketio.init_app(app)

# ── Swagger / API Docs ────────────────────────────────────
try:
    from flasgger import Swagger
    swagger_config = {
        'headers': [],
        'specs': [{
            'endpoint': 'apispec',
            'route': '/apispec.json',
            'rule_filter': lambda rule: True,
            'model_filter': lambda tag: True,
        }],
        'static_url_path': '/flasgger_static',
        'swagger_ui': True,
        'specs_route': '/api/docs/',
    }
    swagger_template = {
        'swagger': '2.0',
        'info': {
            'title': 'RecruitFlow API',
            'description': 'HR Recruitment System — API Documentation',
            'version': '1.0.0',
        },
        'basePath': '/',
        'schemes': ['http', 'https'],
    }
    Swagger(app, config=swagger_config, template=swagger_template)
    log.info("Swagger docs available at /api/docs/")
except Exception as e:
    log.warning(f"Swagger not available ({e})")

@socketio.on('connect')
def handle_connect():
    from modules.auth import get_current_user
    from flask_socketio import join_room, emit
    user = get_current_user()
    if user:
        join_room(f"user_{user['id']}")
        if user['role'] in ['admin', 'hr']:
            join_room('hr_team')
        emit('connected', {'user_id': user['id']})

# ── Sentry Error Monitoring ───────────────────────────────
sentry_dsn = os.environ.get('SENTRY_DSN', '')
if sentry_dsn:
    try:
        import sentry_sdk
        sentry_sdk.init(dsn=sentry_dsn, traces_sample_rate=0.1)
        log.info("Sentry initialized")
    except Exception as e:
        log.warning(f"Sentry init failed ({e})")

# ── Database ───────────────────────────────────────────────
from database import get_db, close_db, init_db
app.teardown_appcontext(close_db)
with app.app_context():
    init_db()
    log.info("Database initialized")

# ── Blueprints ─────────────────────────────────────────────
from modules.auth          import auth_bp
from modules.candidates    import candidates_bp
from modules.notifications import notifications_bp
from modules.analytics     import analytics_bp
from modules.tests         import tests_bp
from modules.jobs          import jobs_bp
from modules.dashboard     import dashboard_bp
from modules.interviews    import interviews_bp
from modules.teams_integration import teams_bp
from modules.twilio_integration import twilio_bp

for bp in [auth_bp, candidates_bp, notifications_bp, analytics_bp, tests_bp, jobs_bp, dashboard_bp, interviews_bp, teams_bp, twilio_bp]:
    app.register_blueprint(bp)

# ── Interview Auto-Reminders (APScheduler) ────────────────
with app.app_context():
    try:
        from modules.interview_reminders import init_scheduler
        init_scheduler(app)
        log.info("Interview reminder scheduler started (daily at 08:00)")
    except Exception as e:
        log.warning(f"Reminder scheduler not started ({e})")

# ── Global Error Handlers ──────────────────────────────────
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

# ── Logging middleware ─────────────────────────────────────
@app.before_request
def before_req():
    g.t0 = time.time()
    uid = session.get('user_id', 'anon')
    if request.path.startswith('/api/'):
        cookie_header = request.headers.get('Cookie', '')
        has_session = 'rf_session' in cookie_header
        log.info(f"→ {request.method} {request.path}  [uid={uid}] [cookie={'YES' if has_session else 'NO'}]")

@app.after_request
def after_req(resp):
    if request.path.startswith('/api/'):
        ms = int((time.time() - getattr(g, 't0', time.time())) * 1000)
        mark = '✓' if resp.status_code < 400 else ('!' if resp.status_code < 500 else '✗')
        set_cookie = resp.headers.get('Set-Cookie', '')
        log.info(f"{mark} {resp.status_code} {request.path} [{ms}ms]{' [SET-COOKIE]' if set_cookie else ''}")
    return resp

# ── Health and Readiness Check routes ──────────────────────
@app.route('/health')
def health():
    """Health check for load balancers and monitoring"""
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
    """Readiness check for Kubernetes"""
    try:
        db = get_db()
        # Verify essential tables exist
        tables = ['users', 'candidates', 'jobs']
        for table in tables:
            result = db.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
                (table,)
            ).fetchone()
            if not result:
                return jsonify({'status': 'not ready', 'missing_table': table}), 503
        
        return jsonify({'status': 'ready'}), 200
    except Exception as e:
        return jsonify({'status': 'not ready', 'error': str(e)}), 503

# ── Static file routes ─────────────────────────────────────
NO_CACHE = {'Cache-Control': 'no-cache, no-store, must-revalidate', 'Pragma': 'no-cache', 'Expires': '0'}

@app.route('/')
def index():
    return render_template('login.html')

@app.route('/reset-password')
def reset_password_page():
    return render_template('reset-password.html')

@app.route('/hr-dashboard.html')
def hr_dashboard_redirect():
    from flask import redirect
    return redirect('/dashboard/')

@app.route('/css/<path:filename>')
@limiter.exempt
def css_files(filename):
    resp = send_from_directory('static/css', filename)
    for k, v in NO_CACHE.items(): resp.headers[k] = v
    return resp

@app.route('/js/<path:filename>')
@limiter.exempt
def js_files(filename):
    resp = send_from_directory('static/js', filename)
    for k, v in NO_CACHE.items(): resp.headers[k] = v
    return resp

@app.route('/uploads/<path:filename>')
@limiter.exempt
def serve_upload(filename):
    from modules.auth import get_current_user
    if not get_current_user():
        from database import err
        return err('Unauthorized', 401)
    return send_from_directory('uploads', filename)

@app.route('/<path:filename>')
@limiter.exempt
def static_files(filename):
    if filename.endswith('.html'):
        return render_template(filename)
    return send_from_directory('static', filename)

# ── Angular SPA catch-all (for production deployment) ──────
@app.route('/app/<path:filename>')
@limiter.exempt
def angular_app(filename):
    return send_from_directory('static/angular', filename)

@app.route('/app')
@app.route('/app/')
def angular_index():
    return send_from_directory('static/angular', 'index.html')

if __name__ == '__main__':
    app.run(debug=False, port=5000, host='0.0.0.0')
