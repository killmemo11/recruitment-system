"""
Celery configuration for asynchronous task processing.
"""
import os
from celery import Celery

# Redis configuration
redis_url = os.environ.get('REDIS_URL', 'redis://localhost:6379/0')

# Create Celery instance
celery = Celery(
    'recruitflow',
    broker=redis_url,
    backend=redis_url,
    include=['modules.notifications', 'modules.backup']
)

# Celery configuration
celery.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
    task_track_started=True,
    task_time_limit=30 * 60,
    task_soft_time_limit=25 * 60,
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=1000,
)

from celery.schedules import crontab
celery.conf.beat_schedule = {
    'daily-backup': {
        'task': 'modules.backup.create_backup',
        'schedule': crontab(hour=2, minute=0),  # Daily at 2:00 AM
    },
}

# NOTE: Do NOT import app here at module level — it causes a circular import
# when celery_worker is imported by app.py.
# The Flask app context is injected via ContextTask defined in app.py.
