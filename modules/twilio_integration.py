"""
RecruitFlow — Twilio WhatsApp / SMS Integration
Sends interview notifications via WhatsApp or SMS.
"""
import logging
from flask import Blueprint, request
from database import query, mutate, ok, err
from modules.auth import require_role
from modules.notifications import encrypt_smtp_password, decrypt_smtp_password

twilio_bp = Blueprint('twilio', __name__)
logger = logging.getLogger(__name__)


def get_twilio_config():
    cfg = query("SELECT * FROM twilio_settings WHERE id=1", one=True)
    if not cfg or not cfg.get('enabled'):
        return None
    return cfg


def send_whatsapp(to_number, body):
    cfg = get_twilio_config()
    if not cfg:
        return False
    account_sid = cfg['account_sid']
    auth_token = decrypt_smtp_password(cfg.get('auth_token', ''))
    from_number = cfg.get('from_number', '')
    if not account_sid or not auth_token or not from_number:
        return False
    try:
        from twilio.rest import Client
        client = Client(account_sid, auth_token)
        msg = client.messages.create(
            body=body,
            from_='whatsapp:' + from_number,
            to='whatsapp:' + to_number
        )
        logger.info(f'[Twilio] WhatsApp sent to {to_number}: {msg.sid}')
        return True
    except Exception as e:
        logger.exception(f'[Twilio] WhatsApp failed to {to_number}: {e}')
        return False


def send_sms(to_number, body):
    cfg = get_twilio_config()
    if not cfg:
        return False
    account_sid = cfg['account_sid']
    auth_token = decrypt_smtp_password(cfg.get('auth_token', ''))
    from_number = cfg.get('from_number', '')
    if not account_sid or not auth_token or not from_number:
        return False
    try:
        from twilio.rest import Client
        client = Client(account_sid, auth_token)
        msg = client.messages.create(
            body=body,
            from_=from_number,
            to=to_number
        )
        logger.info(f'[Twilio] SMS sent to {to_number}: {msg.sid}')
        return True
    except Exception as e:
        logger.exception(f'[Twilio] SMS failed to {to_number}: {e}')
        return False


def send_interview_notification(candidate_name, to_number, stage_name, date_str, time_str, meeting_link=None, address=None, channel='whatsapp'):
    body = (f"Dear {candidate_name},\n"
            f"You are invited for a {stage_name}.\n"
            f"Date: {date_str}\nTime: {time_str}\n")
    if meeting_link:
        body += f"Join: {meeting_link}\n"
    if address:
        body += f"Address: {address}\n"
    body += "Please confirm your attendance via the candidate portal."
    if channel == 'sms':
        return send_sms(to_number, body)
    return send_whatsapp(to_number, body)


# ── Twilio Settings Routes ────────────────────────────────

@twilio_bp.route('/api/settings/twilio', methods=['GET'])
@require_role('admin', 'hr')
def get_twilio_settings():
    cfg = query("SELECT id, account_sid, from_number, enabled FROM twilio_settings WHERE id=1", one=True)
    if not cfg:
        return ok({'account_sid': '', 'from_number': '', 'enabled': 0})
    return ok(cfg)


@twilio_bp.route('/api/settings/twilio', methods=['POST'])
@require_role('admin', 'hr')
def save_twilio_settings():
    d = request.json or {}
    row = query("SELECT id FROM twilio_settings WHERE id=1", one=True)
    auth_token = d.get('auth_token', '')
    existing_token = ''
    if row:
        existing = query("SELECT auth_token FROM twilio_settings WHERE id=1", one=True)
        existing_token = existing.get('auth_token', '') if existing else ''
    if auth_token and auth_token != existing_token:
        encrypted = encrypt_smtp_password(auth_token)
    else:
        encrypted = existing_token
    if row:
        mutate(
            "UPDATE twilio_settings SET account_sid=?, auth_token=?, from_number=?, enabled=?, updated_at=datetime('now') WHERE id=1",
            (d.get('account_sid', ''), encrypted, d.get('from_number', ''), 1 if d.get('enabled') else 0)
        )
    else:
        mutate(
            "INSERT INTO twilio_settings (account_sid, auth_token, from_number, enabled) VALUES (?,?,?,?)",
            (d.get('account_sid', ''), encrypted, d.get('from_number', ''), 1 if d.get('enabled') else 0)
        )
    return ok({'message': 'Twilio settings saved'})


@twilio_bp.route('/api/settings/twilio/test', methods=['POST'])
@require_role('admin', 'hr')
def test_twilio_connection():
    d = request.json or {}
    to_number = d.get('to_number', '')
    if not to_number:
        return err('Please provide a phone number to send the test message to.')
    cfg = get_twilio_config()
    if not cfg:
        return err('Twilio is not enabled. Enable and save settings first.')
    body = "This is a test message from RecruitFlow. Your Twilio integration is working!"
    if d.get('channel', 'whatsapp') == 'sms':
        ok_sent = send_sms(to_number, body)
    else:
        ok_sent = send_whatsapp(to_number, body)
    if ok_sent:
        return ok({'message': f'Test message sent to {to_number} successfully!'})
    return err('Failed to send test message. Check your credentials and try again.')
