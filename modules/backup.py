"""
RecruitFlow — Backup Module
Auto database backups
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
    """Create a compressed gzip backup of the SQLite database"""
    os.makedirs(BACKUP_DIR, exist_ok=True)
    
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    backup_name = f"recruits_backup_{timestamp}.db.gz"
    backup_path = os.path.join(BACKUP_DIR, backup_name)
    
    try:
        # Safe SQLite backup
        with open(DB_PATH, 'rb') as f_in:
            with gzip.open(backup_path, 'wb') as f_out:
                shutil.copyfileobj(f_in, f_out)
        
        size_kb = os.path.getsize(backup_path) // 1024
        log.info(f"✅ Backup created: {backup_name} ({size_kb}KB)")
        
        # Keep only the last 30 backups
        cleanup_old_backups(keep=30)
        
        return {'success': True, 'file': backup_name, 'size_kb': size_kb}
    except Exception as e:
        log.error(f"❌ Backup failed: {e}")
        return {'success': False, 'error': str(e)}

def cleanup_old_backups(keep: int = 30):
    """Delete old backups"""
    try:
        backups = sorted([
            f for f in os.listdir(BACKUP_DIR)
            if f.startswith('recruits_backup_') and f.endswith('.gz')
        ])
        if len(backups) > keep:
            for old in backups[:-keep]:
                os.remove(os.path.join(BACKUP_DIR, old))
                log.info(f"🗑 Deleted old backup: {old}")
    except Exception as e:
        log.warning(f"Cleanup warning: {e}")
