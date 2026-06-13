"""
RecruitFlow — Dashboard Blueprint
Handles the server-side rendering of the main dashboard views using Jinja2 templates.
"""
from flask import Blueprint, render_template, request
from database import query
from modules.auth import require_auth
import json

dashboard_bp = Blueprint('dashboard', __name__, url_prefix='/dashboard')

def get_base_data(page_candidates=False, cand_page=1, cand_per_page=50):
    notifs = query("SELECT * FROM notifications ORDER BY created_at DESC")

    from modules.auth import get_department_filter
    dept_col, dept_val = get_department_filter()
    dept_join = ""
    dept_args = []
    if dept_val:
        dept_join = " AND c.department_id=?"
        dept_args = [dept_val]

    if page_candidates:
        offset = (cand_page - 1) * cand_per_page
        candidates = query(f"""
            SELECT c.*,
                   (SELECT note FROM history h
                    WHERE h.candidate_id = c.id
                    ORDER BY h.created_at DESC
                    LIMIT 1) as last_note
            FROM candidates c
            WHERE 1=1 {dept_join}
            ORDER BY created_at DESC
            LIMIT ? OFFSET ?
        """, dept_args + [cand_per_page, offset])
        total = query(f"SELECT COUNT(*) as total FROM candidates WHERE 1=1 {dept_join}", dept_args, one=True)
        total = total['total'] if total else 0
    else:
        candidates = query(f"""
            SELECT c.*,
                   (SELECT note FROM history h
                    WHERE h.candidate_id = c.id
                    ORDER BY h.created_at DESC
                    LIMIT 1) as last_note
            FROM candidates c
            WHERE 1=1 {dept_join}
            ORDER BY created_at DESC
        """, dept_args)
        total = len(candidates)

    if dept_val:
        jobs = query("""
            SELECT j.*, COUNT(c.id) applicants
            FROM jobs j
            LEFT JOIN candidates c ON c.job_title = j.title
            WHERE j.department_id=?
            GROUP BY j.id
            ORDER BY j.created_at DESC
        """, (dept_val,))
    else:
        jobs = query("""
            SELECT j.*, COUNT(c.id) applicants
            FROM jobs j
            LEFT JOIN candidates c ON c.job_title = j.title
            GROUP BY j.id
            ORDER BY j.created_at DESC
        """)
    return candidates, notifs, jobs, total

@dashboard_bp.context_processor
def inject_global_data():
    return dict(global_notifs=[], global_jobs=[])

@dashboard_bp.route('/')
@require_auth
def index():
    candidates, notifs, jobs, _ = get_base_data()
    return render_template('dashboard/index.html', active_page='dashboard',
                           candidates=candidates, notifs=notifs, jobs=jobs,
                           candidates_json=json.dumps(candidates, default=str),
                           notifs_json=json.dumps(notifs, default=str),
                           jobs_json=json.dumps(jobs, default=str))

@dashboard_bp.route('/pipeline')
@require_auth
def pipeline():
    candidates, notifs, jobs, _ = get_base_data()
    return render_template('dashboard/pipeline.html', active_page='pipeline',
                           candidates=candidates, notifs=notifs, jobs=jobs,
                           candidates_json=json.dumps(candidates, default=str),
                           notifs_json=json.dumps(notifs, default=str),
                           jobs_json=json.dumps(jobs, default=str))

@dashboard_bp.route('/candidates')
@require_auth
def candidates_view():
    stage = request.args.get('stage', 'all')
    search = request.args.get('q', '')
    cand_all, notifs, jobs, _ = get_base_data(page_candidates=False)
    return render_template('dashboard/candidates.html', active_page='candidates',
                           current_stage=stage, search_query=search,
                           candidates=cand_all, notifs=notifs, jobs=jobs,
                           candidates_json=json.dumps(cand_all, default=str),
                           notifs_json=json.dumps(notifs, default=str),
                           jobs_json=json.dumps(jobs, default=str))

@dashboard_bp.route('/notifications')
@require_auth
def notifications_view():
    candidates, notifs, jobs, _ = get_base_data(page_candidates=True, cand_per_page=500)
    return render_template('dashboard/notifications.html', active_page='notifications',
                           candidates=candidates, notifs=notifs, jobs=jobs,
                           candidates_json=json.dumps(candidates, default=str),
                           notifs_json=json.dumps(notifs, default=str),
                           jobs_json=json.dumps(jobs, default=str))

@dashboard_bp.route('/tests')
@require_auth
def tests_view():
    candidates, notifs, jobs, _ = get_base_data(page_candidates=True, cand_per_page=500)
    return render_template('dashboard/tests.html', active_page='tests',
                           candidates=candidates, notifs=notifs, jobs=jobs,
                           candidates_json=json.dumps(candidates, default=str),
                           notifs_json=json.dumps(notifs, default=str),
                           jobs_json=json.dumps(jobs, default=str))

@dashboard_bp.route('/offers')
@require_auth
def offers_view():
    candidates, notifs, jobs, _ = get_base_data(page_candidates=True, cand_per_page=500)
    return render_template('dashboard/offers.html', active_page='offers',
                           candidates=candidates, notifs=notifs, jobs=jobs,
                           candidates_json=json.dumps(candidates, default=str),
                           notifs_json=json.dumps(notifs, default=str),
                           jobs_json=json.dumps(jobs, default=str))

@dashboard_bp.route('/jobs')
@require_auth
def jobs_view():
    candidates, notifs, jobs, _ = get_base_data()
    return render_template('dashboard/jobs.html', active_page='jobs',
                           candidates=candidates, notifs=notifs, jobs=jobs,
                           candidates_json=json.dumps(candidates, default=str),
                           notifs_json=json.dumps(notifs, default=str),
                           jobs_json=json.dumps(jobs, default=str))

@dashboard_bp.route('/interviews')
@require_auth
def interviews_view():
    candidates, notifs, jobs, _ = get_base_data()
    return render_template('dashboard/interviews.html', active_page='interviews',
                           candidates=candidates, notifs=notifs, jobs=jobs,
                           candidates_json=json.dumps(candidates, default=str),
                           notifs_json=json.dumps(notifs, default=str),
                           jobs_json=json.dumps(jobs, default=str))
