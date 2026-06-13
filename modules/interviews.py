"""
RecruitFlow — Interviews Module
Handles: schedule, calendar invites, evaluation, reminders
"""
import smtplib, base64, os, hashlib, time, uuid, logging
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)
from flask import Blueprint, request
from database import query, mutate, ok, err, get_candidate, get_email_settings, get_reminder_settings, get_department_email, insert_notification
from modules.auth import require_role, get_current_user
from modules.constants import STAGE_LABELS
from html import escape as html_escape

interviews_bp = Blueprint('interviews', __name__)

def generate_meeting_link():
    room = f"RecruitFlow-{uuid.uuid4().hex[:8]}-{int(time.time())}"
    return f"https://meet.jit.si/{room}"

def generate_ics(interview, attendees, org_email=''):
    uid = str(uuid.uuid4())
    dtstart_str = f"{interview['date'].replace('-','')}T{interview['time'].replace(':','')}00"
    dtend = (datetime.strptime(f"{interview['date']} {interview['time']}", '%Y-%m-%d %H:%M') + timedelta(minutes=int(interview['duration'] or 60))).strftime('%Y%m%dT%H%M%S')
    location = interview.get('meeting_link', '') or interview.get('address', '')
    # Escape newlines for iCalendar format: literal \\n
    desc_parts = [f"Interview: {interview.get('job_title', '')}"]
    if interview.get('dress_code'):
        desc_parts.append(f"Dress Code: {interview['dress_code']}")
    if interview.get('notes'):
        desc_parts.append(f"Notes: {interview['notes']}")
    desc = '\\n'.join(desc_parts)

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//RecruitFlow//HR System//EN",
        "METHOD:REQUEST",
        "CALSCALE:GREGORIAN",
        "BEGIN:VEVENT",
        f"UID:{uid}",
        f"DTSTART:{dtstart_str}",
        f"DTEND:{dtend}",
        f"SUMMARY:Interview - {interview.get('job_title', '')}",
        f"DESCRIPTION:{desc}",
        f"LOCATION:{location}",
        "STATUS:CONFIRMED",
        "SEQUENCE:0",
    ]
    if org_email:
        lines.append(f"ORGANIZER;CN=RecruitFlow HR:mailto:{org_email}")
    for att in attendees:
        partstat = 'NEEDS-ACTION'
        lines.append(f"ATTENDEE;CUTYPE=INDIVIDUAL;ROLE=REQ-PARTICIPANT;PARTSTAT={partstat};CN={att['name']};X-NUM-GUESTS=0:mailto:{att['email']}")
    lines.extend(["END:VEVENT", "END:VCALENDAR"])
    return "\r\n".join(lines)

def send_interview_invites(interview, attendees):
    stage_labels = {'phone': 'Phone Interview', 'first': '1st Interview', 'second': '2nd Interview', 'third': '3rd Interview'}
    stage_name = stage_labels.get(interview['stage'], interview['stage'])
    date_str = interview['date']
    time_str = interview['time']
    duration = int(interview['duration'] or 60)
    type_label = 'Online (Teams)' if interview['type'] == 'online' else 'In-person'

    # Load SMTP config once
    from modules.notifications import decrypt_smtp_password
    cfg = query("SELECT * FROM email_settings WHERE id=1", one=True)
    if not cfg or not cfg.get('enabled') or not cfg.get('smtp_host') or not cfg.get('smtp_user'):
        import logging
        logging.warn('[Interviews] SMTP not configured, cannot send invites')
        return False
    org_email = cfg['smtp_user']
    org_name = cfg.get('from_name', 'RecruitFlow HR')

    ics_content = generate_ics(interview, attendees, org_email)
    ics_bytes = ics_content.encode('utf-8')

    portal_url = ''
    for att in attendees:
        if att['role'] == 'candidate':
            if not portal_url:
                portal_url = request.host_url.rstrip('/') + '/candidate-portal'
            att['portal_url'] = portal_url
            if interview['type'] == 'online':
                body = (f"<p>Dear {html_escape(att['name'])},</p>"
                        f"<p>You are invited for a <strong>{stage_name}</strong>.</p>"
                        f"<p><strong>Date:</strong> {date_str}<br>"
                        f"<strong>Time:</strong> {time_str}<br>"
                        f"<strong>Duration:</strong> {duration} minutes<br>"
                        f"<strong>Meeting Link:</strong> <a href='{html_escape(interview.get('meeting_link',''))}'>{html_escape(interview.get('meeting_link',''))}</a></p>"
                        f"<p>Please join on time. The calendar invite is attached to this email — open it to add to your calendar.</p>"
                        f"<p>You can also confirm or decline this interview via your portal:<br>"
                        f"<a href='{html_escape(portal_url)}'>{html_escape(portal_url)}</a></p>"
                        f"<p>Best regards,<br>HR Team</p>")
                subject = f"Interview Invitation — {stage_name}"
            else:
                body = (f"<p>Dear {html_escape(att['name'])},</p>"
                        f"<p>You are invited for an <strong>in-person {stage_name.lower()}</strong>.</p>"
                        f"<p><strong>Date:</strong> {date_str}<br>"
                        f"<strong>Time:</strong> {time_str}<br>"
                        f"<strong>Duration:</strong> {duration} minutes<br>"
                        f"<strong>Address:</strong> {html_escape(interview.get('address',''))}</p>"
                        + (f"<p><strong>Dress Code:</strong> {html_escape(interview['dress_code'])}</p>" if interview.get('dress_code') else "")
                        + f"<p>The calendar invite is attached to this email — open it to add to your calendar.</p>"
                        + f"<p>You can also confirm or decline this interview via your portal:<br>"
                        f"<a href='{html_escape(portal_url)}'>{html_escape(portal_url)}</a></p>"
                        f"<p>Best regards,<br>HR Team</p>")
                subject = f"In-person Interview — {stage_name}"
        elif att['role'] == 'hr':
            body = (f"<p>Hi,</p>"
                    f"<p>A <strong>{stage_name}</strong> has been scheduled.</p>"
                    f"<p><strong>Candidate:</strong> {html_escape(interview.get('candidate_name',''))}<br>"
                    f"<strong>Job:</strong> {html_escape(interview.get('job_title',''))}<br>"
                    f"<strong>Type:</strong> {type_label}<br>"
                    f"<strong>Date:</strong> {date_str}<br>"
                    f"<strong>Time:</strong> {time_str}<br>"
                    + (f"<strong>Meeting Link:</strong> {html_escape(interview.get('meeting_link',''))}" if interview['type'] == 'online' else f"<strong>Address:</strong> {html_escape(interview.get('address',''))}")
                    + f"</p><p>You have been added as an attendee. Open the attached calendar invite to confirm.</p>"
                    f"<p>Best regards,<br>RecruitFlow</p>")
            subject = f"Interview Scheduled — {html_escape(interview.get('candidate_name',''))}"
        else:
            body = (f"<p>Hi,</p>"
                    f"<p>A candidate interview has been scheduled for your department.</p>"
                    f"<p><strong>Candidate:</strong> {html_escape(interview.get('candidate_name',''))}<br>"
                    f"<strong>Job:</strong> {html_escape(interview.get('job_title',''))}<br>"
                    f"<strong>Type:</strong> {type_label}<br>"
                    f"<strong>Date:</strong> {date_str}<br>"
                    f"<strong>Time:</strong> {time_str}<br>"
                    + (f"<strong>Meeting Link:</strong> {html_escape(interview.get('meeting_link',''))}" if interview['type'] == 'online' else f"<strong>Address:</strong> {html_escape(interview.get('address',''))}")
                    + f"</p><p>Open the attached calendar invite to add this event to your calendar.</p>"
                    f"<p>Best regards,<br>RecruitFlow</p>")
            subject = f"Interview Scheduled — {html_escape(interview.get('candidate_name',''))}"

        # Build proper multipart/mixed email
        msg = MIMEMultipart('mixed')
        msg['Subject'] = subject
        msg['To'] = att['email']
        msg['From'] = f"{org_name} <{org_email}>"
        msg['X-Mailer'] = 'RecruitFlow HR System'

        # Part 1: multipart/alternative (plain + html body)
        alt = MIMEMultipart('alternative')
        alt.attach(MIMEText(body.replace('<br>','\n').replace('<p>','').replace('</p>','\n\n'), 'plain', 'utf-8'))
        alt.attach(MIMEText(f"<html><body>{body}</body></html>", 'html', 'utf-8'))
        msg.attach(alt)

        # Part 2: text/calendar inline (for automatic calendar processing)
        ics_inline = MIMEText(ics_content, 'calendar', 'utf-8')
        ics_inline.add_header('Content-Disposition', 'inline')
        ics_inline.set_param('method', 'REQUEST')
        msg.attach(ics_inline)

        # Part 3: .ics file attachment (for manual download / double-click)
        ics_att = MIMEBase('application', 'ics', name='invite.ics')
        ics_att.set_payload(ics_bytes)
        encoders.encode_base64(ics_att)
        ics_att.add_header('Content-Disposition', 'attachment', filename='invite.ics')
        msg.attach(ics_att)

        # Send via SMTP
        try:
            pw = decrypt_smtp_password(cfg.get('smtp_pass', ''))
            with smtplib.SMTP(cfg['smtp_host'], int(cfg['smtp_port'])) as server:
                server.ehlo()
                server.starttls()
                server.ehlo()
                server.login(cfg['smtp_user'], pw)
                server.sendmail(org_email, [att['email']], msg.as_string())
        except Exception as e:
            import logging
            logging.exception(f'[Interviews] Failed to send invite to {att["email"]}: {e}')
            # Continue sending to other attendees even if one fails

        # ── Send WhatsApp/SMS via Twilio for candidate ──
        if att['role'] == 'candidate' and interview.get('candidate_phone'):
            try:
                from modules.twilio_integration import send_interview_notification
                phone = interview['candidate_phone']
                send_interview_notification(
                    candidate_name=att['name'],
                    to_number=phone,
                    stage_name=stage_name,
                    date_str=date_str,
                    time_str=time_str,
                    meeting_link=interview.get('meeting_link'),
                    address=interview.get('address'),
                    channel='whatsapp'
                )
            except Exception as e:
                logging.exception(f'[Interviews] Twilio notification failed: {e}')

    return True

def build_attendees_list(interview_id):
    """Rebuild the attendees list from DB for a given interview"""
    interview = query("""
        SELECT i.*, c.name as candidate_name, c.email as candidate_email,
               j.department_id
        FROM interview_schedule i
        JOIN candidates c ON c.id = i.candidate_id
        LEFT JOIN jobs j ON j.id = c.job_id
        WHERE i.id=?
    """, (interview_id,), one=True)
    if not interview:
        return None, []
    attendees = []
    attendees.append({'name': interview['candidate_name'], 'email': interview['candidate_email'], 'role': 'candidate'})
    hr_row = query("SELECT hr_email, admin_email FROM reminder_settings WHERE id=1", one=True)
    if hr_row and hr_row.get('hr_email'):
        attendees.append({'name': 'HR', 'email': hr_row['hr_email'], 'role': 'hr'})
    if hr_row and hr_row.get('admin_email'):
        attendees.append({'name': 'Admin', 'email': hr_row['admin_email'], 'role': 'admin'})
    dept_id = interview.get('department_id')
    if dept_id:
        dept_row = query("SELECT email FROM department_emails WHERE department_id=?", (dept_id,), one=True)
        if dept_row and dept_row.get('email'):
            attendees.append({'name': 'Department Manager', 'email': dept_row['email'], 'role': 'manager'})
    return interview, attendees

def send_interview_invites_by_notification(interview_id):
    interview, attendees = build_attendees_list(interview_id)
    if not interview:
        return False
    # Ensure attendees are stored in DB for .ics generation
    existing = query("SELECT COUNT(*) as cnt FROM interview_attendees WHERE interview_id=?", (interview_id,), one=True)
    if not existing or existing['cnt'] == 0:
        for att in attendees:
            mutate("INSERT INTO interview_attendees (interview_id, name, email, role) VALUES (?,?,?,?)",
                   (interview_id, att['name'], att['email'], att['role']))
    return send_interview_invites(interview, attendees)

# ── Routes ────────────────────────────────────────────────

@interviews_bp.route('/api/interviews/schedule', methods=['POST'])
@require_role('admin', 'hr')
def schedule_interview():
    d = request.json or {}
    cid = d.get('candidate_id')
    if not cid:
        return err('candidate_id is required')
    stage = d.get('stage', 'phone')
    itype = d.get('type', 'online')
    date = d.get('date', '')
    time = d.get('time', '')
    if not date or not time:
        return err('date and time are required')

    candidate = query("SELECT c.*, j.title as job_title, j.department_id FROM candidates c LEFT JOIN jobs j ON j.id = c.job_id WHERE c.id=?", (cid,), one=True)
    if not candidate:
        return err('Candidate not found')

    # Generate meeting link for online
    meeting_link = d.get('meeting_link', '')
    if itype == 'online':
        if not meeting_link:
            # Try Teams API first, fall back to Jitsi
            try:
                from modules.teams_integration import create_teams_meeting, get_teams_config
                teams_cfg = get_teams_config()
                if teams_cfg and teams_cfg.get('enabled'):
                    stage_labels = {'phone': 'Phone Interview', 'first': '1st Interview', 'second': '2nd Interview', 'third': '3rd Interview'}
                    stage_name = stage_labels.get(stage, stage)
                    start_dt = datetime.strptime(f"{date} {time}", '%Y-%m-%d %H:%M')
                    end_dt = start_dt + timedelta(minutes=int(d.get('duration', 60)))
                    subject = f"Interview - {candidate['name']} - {candidate.get('job_title','')} - {stage_name}"
                    result = create_teams_meeting(subject, start_dt, end_dt)
                    if result and result.get('join_url'):
                        meeting_link = result['join_url']
                        logger.info(f'[Interviews] Teams meeting created: {meeting_link}')
            except Exception as e:
                logger.exception(f'[Interviews] Teams API failed, falling back to Jitsi: {e}')
            if not meeting_link:
                meeting_link = generate_meeting_link()

    iid = mutate(
        """INSERT INTO interview_schedule
           (candidate_id, job_title, stage, type, date, time, duration, meeting_link, address, dress_code, notes)
           VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
        (cid, candidate.get('job_title', ''), stage, itype,
         date, time, int(d.get('duration', 60)),
         meeting_link, d.get('address', ''),
         d.get('dress_code', ''), d.get('notes', ''))
    )

    interview = query("SELECT * FROM interview_schedule WHERE id=?", (iid,), one=True)
    interview['candidate_name'] = candidate['name']

    # Build attendees list
    attendees = []
    # Candidate
    attendees.append({'name': candidate['name'], 'email': candidate['email'], 'role': 'candidate'})

    # HR + Admin emails from settings
    hr_row = query("SELECT hr_email, admin_email FROM reminder_settings WHERE id=1", one=True)
    if hr_row and hr_row.get('hr_email'):
        attendees.append({'name': 'HR', 'email': hr_row['hr_email'], 'role': 'hr'})
    if hr_row and hr_row.get('admin_email'):
        attendees.append({'name': 'Admin', 'email': hr_row['admin_email'], 'role': 'admin'})

    # Department manager email
    dept_id = candidate.get('department_id')
    if dept_id:
        dept_row = query("SELECT email FROM department_emails WHERE department_id=?", (dept_id,), one=True)
        if dept_row and dept_row.get('email'):
            attendees.append({'name': 'Department Manager', 'email': dept_row['email'], 'role': 'manager'})

    # Insert attendees to DB
    for att in attendees:
        mutate("INSERT INTO interview_attendees (interview_id, name, email, role) VALUES (?,?,?,?)",
               (iid, att['name'], att['email'], att['role']))

    mode = d.get('mode', 'send')  # 'draft' or 'send'

    # auto-move candidate to the interview stage
    old_stage = candidate['stage']
    if old_stage != stage:
        mutate("UPDATE candidates SET stage=? WHERE id=?", (stage, cid))
        mutate("INSERT INTO history (candidate_id,stage,note) VALUES (?,?,?)",
               (cid, stage, f'Interview scheduled: {stage}'))

    # ── Create notification center record ──
    stage_labels = {'phone': 'Phone Interview', 'first': '1st Interview', 'second': '2nd Interview', 'third': '3rd Interview'}
    stage_name = stage_labels.get(stage, stage)
    type_label = 'Online (Teams)' if itype == 'online' else 'In-person'
    notif_title = f"Interview Invitation — {stage_name}"
    body = (f"Candidate: {candidate['name']}\n"
            f"Job: {candidate.get('job_title', '')}\n"
            f"Stage: {stage_name}\n"
            f"Type: {type_label}\n"
            f"Date: {date}\n"
            f"Time: {time}\n"
            f"Duration: {d.get('duration', 60)} min\n")
    if itype == 'online':
        body += f"Link: {meeting_link}\n"
    else:
        body += f"Address: {d.get('address', '')}\n"
        if d.get('dress_code'):
            body += f"Dress Code: {d['dress_code']}\n"

    sent_val = 1 if mode == 'send' else 0
    mutate(
        "INSERT INTO notifications (candidate_id, interview_id, channel, title, body, sent, email_sent) VALUES (?,?,?,?,?,?,?)",
        (cid, iid, 'email', notif_title, body, sent_val, sent_val)
    )

    # Send invites immediately if mode is 'send'
    if mode == 'send':
        send_interview_invites(interview, attendees)

    audit_log_action = 'schedule_interview'
    try:
        from database import audit_log
        u = get_current_user()
        audit_log(u['id'] if u else None, u['name'] if u else 'HR', audit_log_action, 'interview', iid,
                  details=f"{stage} interview for {candidate['name']}")
        from extensions import socketio
        socketio.emit('candidate_updated', {
            'candidate_id': cid, 'stage': stage,
            'name': candidate['name'], 'timestamp': datetime.utcnow().isoformat()
        }, room='hr_team')
    except:
        pass

    msg = 'Interview draft created — review in Notification Center' if mode == 'draft' else 'Interview scheduled & invitations sent'
    return ok({'id': iid, 'message': msg, 'draft': mode == 'draft'})

@interviews_bp.route('/api/interviews/upcoming', methods=['GET'])
@require_role('admin', 'hr')
def upcoming_interviews():
    rows = query("""
        SELECT i.*, c.name as candidate_name, c.email as candidate_email, c.phone as candidate_phone,
               ia.calendar_status as candidate_status
        FROM interview_schedule i
        JOIN candidates c ON c.id = i.candidate_id
        LEFT JOIN interview_attendees ia ON ia.interview_id = i.id AND ia.role = 'candidate'
        WHERE i.status IN ('scheduled','completed')
        ORDER BY i.date ASC, i.time ASC
    """)
    return ok(rows)

@interviews_bp.route('/api/interviews/candidate/<int:cid>', methods=['GET'])
@require_role('admin', 'hr')
def candidate_interviews(cid):
    rows = query("""
        SELECT i.*, c.name as candidate_name
        FROM interview_schedule i
        JOIN candidates c ON c.id = i.candidate_id
        WHERE i.candidate_id = ?
        ORDER BY i.created_at DESC
    """, (cid,))
    return ok(rows)

@interviews_bp.route('/api/interviews/<int:iid>/status', methods=['PUT'])
@require_role('admin', 'hr')
def update_interview_status(iid):
    d = request.json or {}
    status = d.get('status', 'completed')
    mutate("UPDATE interview_schedule SET status=? WHERE id=?", (status, iid))
    return ok({'id': iid, 'status': status})

@interviews_bp.route('/api/interviews/<int:iid>/send', methods=['POST'])
@require_role('admin', 'hr')
def send_interview_draft(iid):
    interview = query("SELECT * FROM interview_schedule WHERE id=?", (iid,), one=True)
    if not interview:
        return err('Interview not found')
    result = send_interview_invites_by_notification(iid)
    if not result:
        return err('Failed to send invites. Check SMTP config.')
    # Update notification to sent
    mutate("UPDATE notifications SET sent=1, email_sent=1 WHERE interview_id=?", (iid,))
    return ok({'message': 'Interview invitations sent!'})

# ── Public endpoints for Candidate Portal ────────────────

@interviews_bp.route('/api/public/interviews/<email>', methods=['GET'])
def public_candidate_interviews(email):
    candidate = query("SELECT id, name FROM candidates WHERE email=? LIMIT 1", (email,), one=True)
    if not candidate:
        return ok([])
    rows = query("""
        SELECT i.id, i.stage, i.type, i.date, i.time, i.duration,
               i.meeting_link, i.address, i.dress_code, i.status,
               ia.calendar_status
        FROM interview_schedule i
        LEFT JOIN interview_attendees ia ON ia.interview_id = i.id AND ia.role = 'candidate'
        WHERE i.candidate_id = ? AND i.status = 'scheduled'
        ORDER BY i.date ASC, i.time ASC
    """, (candidate['id'],))
    return ok(rows)


from extensions import csrf, limiter

@interviews_bp.route('/api/public/interviews/<int:iid>/attend', methods=['POST'])
@csrf.exempt
def public_attend_interview(iid):
    d = request.json or {}
    email = d.get('email', '')
    action = d.get('action', 'accepted')  # 'accepted' or 'declined'
    if action not in ('accepted', 'declined'):
        return err('Invalid action')
    interview = query("SELECT i.*, ia.id as att_id FROM interview_schedule i "
                      "JOIN interview_attendees ia ON ia.interview_id = i.id AND ia.role = 'candidate' "
                      "WHERE i.id=?", (iid,), one=True)
    if not interview:
        return err('Interview not found')
    candidate = query("SELECT id, email FROM candidates WHERE id=?", (interview['candidate_id'],), one=True)
    if not candidate or candidate['email'].lower() != email.lower():
        return err('Email does not match this interview')
    mutate("UPDATE interview_attendees SET calendar_status=? WHERE id=?",
           (action, interview['att_id']))
    return ok({'status': action, 'interview_id': iid})


@interviews_bp.route('/api/interviews/reminders/trigger', methods=['POST'])
@require_role('admin', 'hr')
def trigger_reminders():
    from modules.interview_reminders import send_interview_reminders
    count = send_interview_reminders()
    return ok({'sent': count, 'message': f'{count} reminder(s) sent for tomorrow interviews'})

@interviews_bp.route('/api/interviews/followup/trigger', methods=['POST'])
@require_role('admin', 'hr')
def trigger_followup():
    from modules.interview_reminders import check_pending_evaluations
    count = check_pending_evaluations()
    return ok({'found': count, 'message': f'{count} pending evaluation(s) found — notifications created'})

@interviews_bp.route('/api/interviews/defaults', methods=['GET'])
@require_role('admin', 'hr')
def get_interview_defaults():
    row = query("SELECT * FROM interview_defaults WHERE id=1", one=True)
    if not row:
        return ok({'office_address': '', 'dress_code_notes': '', 'default_meeting_platform': ''})
    return ok(row)

@interviews_bp.route('/api/interviews/defaults', methods=['POST'])
@require_role('admin', 'hr')
def save_interview_defaults():
    d = request.json or {}
    row = query("SELECT id FROM interview_defaults WHERE id=1", one=True)
    if row:
        mutate("""UPDATE interview_defaults SET office_address=?, dress_code_notes=?, default_meeting_platform=?, updated_at=datetime('now') WHERE id=1""",
               (d.get('office_address', ''), d.get('dress_code_notes', ''), d.get('default_meeting_platform', '')))
    else:
        mutate("""INSERT INTO interview_defaults (office_address, dress_code_notes, default_meeting_platform) VALUES (?,?,?)""",
               (d.get('office_address', ''), d.get('dress_code_notes', ''), d.get('default_meeting_platform', '')))
    return ok({'message': 'Saved'})
