STAGES_ORDER = ['applied','screening','phone','first','second','third','offer','rejected']

STAGE_LABELS = {
    'phone': 'Phone Interview', 'first': '1st Interview',
    'second': '2nd Interview', 'third': '3rd Interview / Final',
    'applied': 'Applied', 'screening': 'Screening',
    'offer': 'Offer', 'rejected': 'Rejected'
}

STAGES = [
    {'id': 'applied', 'name': 'Applied', 'color': '#6b7280'},
    {'id': 'screening', 'name': 'Screening', 'color': '#3b82f6'},
    {'id': 'phone', 'name': 'Phone Interview', 'color': '#8b5cf6'},
    {'id': 'first', 'name': '1st Interview', 'color': '#f59e0b'},
    {'id': 'second', 'name': '2nd Interview', 'color': '#f97316'},
    {'id': 'third', 'name': '3rd Interview', 'color': '#ef4444'},
    {'id': 'offer', 'name': 'Offer', 'color': '#10b981'},
    {'id': 'rejected', 'name': 'Rejected', 'color': '#6b7280'}
]

ALLOWED_MIME = {
    'application/pdf',
    'application/msword',
    'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
}
ALLOWED_EXT = {'pdf', 'doc', 'docx'}
MAX_FILE_SIZE = 10 * 1024 * 1024
UPLOAD_FOLDER = 'static/uploads'
