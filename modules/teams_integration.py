"""
RecruitFlow — Microsoft Teams / Graph API Integration
Creates real Teams meetings for online interviews.
"""
import json, base64, hashlib, os, logging, requests
from datetime import datetime, timedelta
from flask import Blueprint, request
from database import query, mutate, ok, err
from modules.auth import require_role, get_current_user
from modules.notifications import encrypt_smtp_password, decrypt_smtp_password

teams_bp = Blueprint('teams', __name__)

logger = logging.getLogger(__name__)

TOKEN_URL = "https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token"
GRAPH_MEETINGS_URL = "https://graph.microsoft.com/v1.0/users/{user}/onlineMeetings"
SCOPE = "https://graph.microsoft.com/.default"

def get_teams_config():
    cfg = query("SELECT * FROM teams_settings WHERE id=1", one=True)
    if not cfg or not cfg.get('enabled'):
        return None
    return cfg

def get_access_token():
    cfg = get_teams_config()
    if not cfg:
        return None
    tenant = cfg['tenant_id']
    client_id = cfg['client_id']
    client_secret = decrypt_smtp_password(cfg.get('client_secret', ''))
    if not tenant or not client_id or not client_secret:
        return None
    url = TOKEN_URL.format(tenant=tenant)
    data = {
        'client_id': client_id,
        'client_secret': client_secret,
        'scope': SCOPE,
        'grant_type': 'client_credentials'
    }
    try:
        r = requests.post(url, data=data, timeout=15)
        r.raise_for_status()
        return r.json().get('access_token')
    except Exception as e:
        logger.exception(f'[Teams] Failed to get access token: {e}')
        return None

def create_teams_meeting(subject, start_datetime, end_datetime, attendees=None):
    token = get_access_token()
    if not token:
        return None
    cfg = get_teams_config()
    # Use the first available user (the client_id user) as organizer
    organizer_user = cfg.get('client_id', '')
    url = GRAPH_MEETINGS_URL.format(user=organizer_user)
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json'
    }
    payload = {
        'subject': subject,
        'startDateTime': start_datetime.strftime('%Y-%m-%dT%H:%M:%SZ'),
        'endDateTime': end_datetime.strftime('%Y-%m-%dT%H:%M:%SZ'),
    }
    if attendees:
        payload['participants'] = {
            'attendees': [
                {
                    'identity': {
                        'user': {
                            'displayName': att.get('name', ''),
                            'email': att.get('email', '')
                        }
                    },
                    'role': 'presenter' if att.get('role') == 'candidate' else 'attendee'
                }
                for att in attendees if att.get('email')
            ]
        }
    try:
        r = requests.post(url, headers=headers, json=payload, timeout=15)
        r.raise_for_status()
        data = r.json()
        join_url = data.get('joinWebUrl') or data.get('onlineMeeting', {}).get('joinUrl', '')
        meeting_id = data.get('id', '')
        return {
            'join_url': join_url,
            'meeting_id': meeting_id,
            'raw': data
        }
    except Exception as e:
        logger.exception(f'[Teams] Failed to create meeting: {e}')
        return None

# ── Teams Settings Routes ─────────────────────────────────

@teams_bp.route('/api/settings/teams', methods=['GET'])
@require_role('admin', 'hr')
def get_teams_settings():
    cfg = query("SELECT id, tenant_id, client_id, enabled FROM teams_settings WHERE id=1", one=True)
    if not cfg:
        return ok({'tenant_id': '', 'client_id': '', 'enabled': 0})
    return ok(cfg)

@teams_bp.route('/api/settings/teams', methods=['POST'])
@require_role('admin', 'hr')
def save_teams_settings():
    d = request.json or {}
    row = query("SELECT id FROM teams_settings WHERE id=1", one=True)
    client_secret = d.get('client_secret', '')
    existing_secret = ''
    if row:
        existing = query("SELECT client_secret FROM teams_settings WHERE id=1", one=True)
        existing_secret = existing.get('client_secret', '') if existing else ''
    if client_secret and client_secret != existing_secret:
        encrypted = encrypt_smtp_password(client_secret)
    else:
        encrypted = existing_secret
    if row:
        mutate(
            "UPDATE teams_settings SET tenant_id=?, client_id=?, client_secret=?, enabled=?, updated_at=datetime('now') WHERE id=1",
            (d.get('tenant_id', ''), d.get('client_id', ''), encrypted, 1 if d.get('enabled') else 0)
        )
    else:
        mutate(
            "INSERT INTO teams_settings (tenant_id, client_id, client_secret, enabled) VALUES (?,?,?,?)",
            (d.get('tenant_id', ''), d.get('client_id', ''), encrypted, 1 if d.get('enabled') else 0)
        )
    return ok({'message': 'Teams settings saved'})

@teams_bp.route('/api/settings/teams/test', methods=['POST'])
@require_role('admin', 'hr')
def test_teams_connection():
    token = get_access_token()
    if not token:
        return err('Failed to authenticate with Microsoft Graph. Check your credentials.')
    try:
        headers = {'Authorization': f'Bearer {token}'}
        r = requests.get('https://graph.microsoft.com/v1.0/me', headers=headers, timeout=10)
        r.raise_for_status()
        return ok({'message': 'Connection successful! Microsoft Graph API is accessible.'})
    except Exception as e:
        return err(f'Connection failed: {e}')
