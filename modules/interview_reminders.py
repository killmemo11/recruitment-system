"""
RecruitFlow — Interview Auto-Reminders
Sends day-before reminder emails to all interview attendees.
"""
import logging
from datetime import datetime, timedelta
from html import escape as html_escape

from database import query, mutate, get_reminder_settings, get_department_email, insert_notification
from modules.constants import STAGE_LABELS

logger = logging.getLogger(__name__)


def send_interview_reminders():
    """
    Find interviews scheduled for tomorrow and send reminder emails
    to all attendees (candidate, HR, admin, department manager).
    Returns count of reminders sent.
    """
    tomorrow = (datetime.utcnow() + timedelta(days=1)).strftime('%Y-%m-%d')
    rows = query("""
        SELECT i.*, c.name as candidate_name, c.email as candidate_email,
               j.department_id
        FROM interview_schedule i
        JOIN candidates c ON c.id = i.candidate_id
        LEFT JOIN jobs j ON j.id = c.job_id
        WHERE i.date = ? AND i.status = 'scheduled'
    """, (tomorrow,))

    if not rows:
        logger.info(f'[Reminders] No interviews scheduled for {tomorrow}')
        return 0

    total = 0
    for interview in rows:
        try:
            total += _send_reminder_for(interview)
        except Exception as e:
            logger.exception(f'[Reminders] Failed to send reminder for interview {interview["id"]}: {e}')

    logger.info(f'[Reminders] Sent {total} reminder(s) for {len(rows)} interview(s) on {tomorrow}')
    return total


def _send_reminder_for(interview):
    """Send reminder emails to all attendees for a single interview."""
    from modules.notifications import send_email_notification

    stage_name = STAGE_LABELS.get(interview['stage'], interview['stage'])
    date_str = interview['date']
    time_str = interview['time'][:5]
    duration = int(interview['duration'] or 60)
    itype = interview['type']
    type_label = 'Online (Teams)' if itype == 'online' else 'In-person'
    job_title = interview.get('job_title', '')

    # Build attendees
    attendees = [{'name': interview['candidate_name'], 'email': interview['candidate_email'], 'role': 'candidate'}]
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

    sent_count = 0
    for att in attendees:
        if att['role'] == 'candidate':
            subject = f"⏰ Reminder: {stage_name} Tomorrow — {job_title}"
            if itype == 'online':
                link = html_escape(interview.get('meeting_link', ''))
                body = (f"<p>Dear {html_escape(att['name'])},</p>"
                        f"<p>This is a friendly reminder that you have a <strong>{stage_name}</strong> "
                        f"scheduled for <strong>tomorrow</strong>.</p>"
                        f"<p><strong>Date:</strong> {date_str}<br>"
                        f"<strong>Time:</strong> {time_str}<br>"
                        f"<strong>Duration:</strong> {duration} minutes<br>"
                        f"<strong>Meeting Link:</strong> <a href='{link}'>{link}</a></p>"
                        f"<p>Please ensure you have a stable internet connection before the meeting.</p>"
                        f"<p>Best regards,<br>HR Team</p>")
            else:
                address = html_escape(interview.get('address', ''))
                dress = html_escape(interview['dress_code']) if interview.get('dress_code') else ''
                body = (f"<p>Dear {html_escape(att['name'])},</p>"
                        f"<p>This is a friendly reminder that you have an <strong>in-person {stage_name.lower()}</strong> "
                        f"scheduled for <strong>tomorrow</strong>.</p>"
                        f"<p><strong>Date:</strong> {date_str}<br>"
                        f"<strong>Time:</strong> {time_str}<br>"
                        f"<strong>Duration:</strong> {duration} minutes<br>"
                        f"<strong>Address:</strong> {address}</p>"
                        + (f"<p><strong>Dress Code:</strong> {dress}</p>" if dress else "")
                        + "<p>Please arrive at least 10 minutes early.</p>"
                        f"<p>Best regards,<br>HR Team</p>")
        else:
            subject = f"⏰ Interview Reminder: {interview['candidate_name']} — {stage_name} Tomorrow"
            cand = html_escape(interview['candidate_name'])
            job = html_escape(job_title)
            body = (f"<p>Hi,</p><p>This is a reminder that <strong>{cand}</strong> has a "
                    f"<strong>{stage_name}</strong> scheduled for <strong>tomorrow</strong>.</p>"
                    f"<p><strong>Date:</strong> {date_str}<br>"
                    f"<strong>Time:</strong> {time_str}<br>"
                    f"<strong>Duration:</strong> {duration} minutes<br>"
                    f"<strong>Type:</strong> {type_label}</p>")
            if itype == 'online':
                body += f"<p><strong>Meeting Link:</strong> {html_escape(interview.get('meeting_link', ''))}</p>"
            else:
                body += f"<p><strong>Address:</strong> {html_escape(interview.get('address', ''))}</p>"
            body += "<p>Best regards,<br>RecruitFlow System</p>"

        success, _ = send_email_notification(att['email'], att['name'], subject, body)
        if success:
            sent_count += 1

    # Log reminder in notifications table
    type_label = 'Online (Teams)' if itype == 'online' else 'In-person'
    notif_title = f"Reminder: {stage_name} Tomorrow"
    notif_body = (f"Candidate: {interview['candidate_name']}\n"
                  f"Job: {job_title}\nDate: {date_str}\nTime: {time_str}\n"
                  f"Type: {type_label}\nReminder sent to {len(attendees)} attendee(s)")
    mutate(
        "INSERT INTO notifications (candidate_id, channel, title, body, sent, email_sent) VALUES (?,?,?,?,?,?)",
        (interview['candidate_id'], 'email', notif_title, notif_body, 1, 1)
    )

    return sent_count


def check_pending_evaluations():
    """
    Find past-due interviews where no evaluation/scorecard was submitted.
    Creates notification for HR to follow up.
    Returns count of pending evaluations found.
    """
    today = datetime.utcnow().strftime('%Y-%m-%d')
    rows = query("""
        SELECT i.*, c.name as candidate_name, c.email as candidate_email,
               j.department_id
        FROM interview_schedule i
        JOIN candidates c ON c.id = i.candidate_id
        LEFT JOIN jobs j ON j.id = c.job_id
        WHERE i.date < ? AND i.status = 'scheduled'
          AND i.id NOT IN (
              SELECT interview_id FROM notifications
              WHERE interview_id IS NOT NULL
                AND title LIKE 'Follow-up:%'
          )
        ORDER BY i.date ASC
    """, (today,))

    for interview in rows:
        stage_name = STAGE_LABELS.get(interview['stage'], interview['stage'])
        notif_title = f"Follow-up: {stage_name} — {interview['candidate_name']}"
        notif_body = (f"Candidate: {interview['candidate_name']}\n"
                      f"Job: {interview.get('job_title', '')}\n"
                      f"Date was: {interview['date']} at {interview['time'][:5]}\n"
                      f"Type: {'Online' if interview['type'] == 'online' else 'In-person'}\n"
                      f"Status: Pending evaluation — please complete the scorecard.")
        mutate(
            "INSERT INTO notifications (candidate_id, interview_id, channel, title, body, sent, email_sent) VALUES (?,?,?,?,?,?,?)",
            (interview['candidate_id'], interview['id'], 'email', notif_title, notif_body, 0, 0)
        )

    if rows:
        logger.info(f'[Follow-up] Created {len(rows)} follow-up notification(s) for past-due interviews')
    return len(rows)


def init_scheduler(app):
    """Start APScheduler to run reminders daily."""
    try:
        from apscheduler.schedulers.background import BackgroundScheduler
        scheduler = BackgroundScheduler()
        scheduler.add_job(
            func=send_interview_reminders,
            trigger='cron',
            hour=8,
            minute=0,
            id='interview_reminders',
            name='Send day-before interview reminders',
            replace_existing=True,
        )
        scheduler.add_job(
            func=check_pending_evaluations,
            trigger='cron',
            hour=8,
            minute=30,
            id='pending_evaluations',
            name='Check interviews pending evaluation',
            replace_existing=True,
        )
        scheduler.start()
        logger.info('[Reminders] APScheduler started — daily interview reminders at 08:00')
    except Exception as e:
        logger.exception(f'[Reminders] Failed to start scheduler: {e}')
