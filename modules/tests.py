"""
RecruitFlow — Tests Module
Handles: questions CRUD, candidate test submission, auto-scoring
"""
import json, time
from flask import Blueprint, request
from database import query, mutate, ok, err
from modules.auth import require_auth, require_role

import threading

# Cache for MCQ questions (used in test scoring)
_cache_lock = threading.Lock()
_mcq_questions_cache = {'data': None, 'timestamp': 0}
MCQ_QUESTIONS_CACHE_TTL = 300  # 5 minutes

def get_mcq_questions(category=None):
    """Get MCQ questions with thread-safe caching. Optionally filter by category."""
    global _mcq_questions_cache
    now = time.time()
    with _cache_lock:
        if _mcq_questions_cache['data'] is None or now - _mcq_questions_cache['timestamp'] > MCQ_QUESTIONS_CACHE_TTL:
            rows = query("SELECT * FROM test_questions WHERE type='mcq' ORDER BY id")
            _mcq_questions_cache = {'data': rows, 'timestamp': now}
        data = _mcq_questions_cache['data']
    if category:
        data = [q for q in data if q['category'] == category]
    return data

def invalidate_mcq_cache():
    """Invalidate MCQ questions cache"""
    global _mcq_questions_cache
    with _cache_lock:
        _mcq_questions_cache = {'data': None, 'timestamp': 0}

tests_bp = Blueprint('tests', __name__)

@tests_bp.route('/api/questions', methods=['GET'])
def get_questions():
    cat = request.args.get('category', 'tech')
    page = int(request.args.get('page', 1))
    per_page = min(int(request.args.get('per_page', 20)), 100)
    offset = (page - 1) * per_page

    rows = query("SELECT * FROM test_questions WHERE category=? ORDER BY id LIMIT ? OFFSET ?",
                 (cat, per_page, offset))

    total_result = query("SELECT COUNT(*) as total FROM test_questions WHERE category=?", (cat,), one=True)
    total = total_result['total']

    # Hide correct answer from public; only admin/hr see it
    from modules.auth import get_current_user
    user = get_current_user()
    is_staff = user and user.get('role') in ('admin', 'hr')
    if not is_staff:
        for row in rows:
            row.pop('correct', None)

    return ok({
        'data': rows,
        'pagination': {
            'page': page,
            'per_page': per_page,
            'total': total,
            'pages': (total + per_page - 1) // per_page
        }
    })

@tests_bp.route('/api/questions', methods=['POST'])
@require_role('admin', 'hr')
def add_question():
    d = request.json or {}
    if not d.get('question'):
        return err('question text is required')
    qid = mutate(
        "INSERT INTO test_questions (category,type,question,options,correct) VALUES (?,?,?,?,?)",
        (d.get('category', 'tech'), d.get('type', 'mcq'), d['question'],
         json.dumps(d['options']) if d.get('options') else None,
         d.get('correct'))
    )
    # Invalidate MCQ questions cache
    invalidate_mcq_cache()
    return ok({'id': qid})

@tests_bp.route('/api/questions/<int:qid>', methods=['DELETE'])
@require_role('admin', 'hr')
def delete_question(qid):
    mutate("DELETE FROM test_questions WHERE id=?", (qid,))
    # Invalidate MCQ questions cache
    invalidate_mcq_cache()
    return ok({'deleted': qid})

from extensions import csrf, limiter

@tests_bp.route('/api/candidates/<int:cid>/test', methods=['POST'])
@csrf.exempt
@limiter.limit("3 per minute")
def submit_test(cid):
    """Public endpoint — candidate submits their answers."""
    d        = request.json or {}
    answers  = d.get('answers', {})
    duration = d.get('duration', 0)
    email    = d.get('email', '')

    c = query("SELECT * FROM candidates WHERE id=?", (cid,), one=True)
    if not c:
        return err('Candidate not found', 404)
    if not email or email.lower() != c.get('email', '').lower():
        return err('Email verification failed', 403)
    category = 'tech' if c.get('technical') else 'general'

    questions = get_mcq_questions(category)
    correct   = sum(1 for q in questions
                    if str(answers.get(str(q['id']))) == str(q['correct']))
    score     = round((correct / len(questions)) * 100) if questions else 0
    mutate("INSERT INTO test_submissions (candidate_id,answers,score,duration) VALUES (?,?,?,?)",
           (cid, json.dumps(answers), score, duration))
    mutate("UPDATE candidates SET test_done=1, test_score=? WHERE id=?", (score, cid))
    mutate("INSERT INTO history (candidate_id,stage,note) VALUES (?,?,?)",
           (cid, 'test', f'Test submitted — score: {score}%'))
    return ok({'score': score})
