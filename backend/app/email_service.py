"""
Email delivery service for the Smart Attendance & Behaviour Monitoring System.

Sends attendance + behaviour report emails to students and parents/guardians
after a class session ends. Uses Python's built-in `smtplib` (no extra
dependencies) and reads SMTP configuration from environment variables, which
can either be exported normally or placed in a `backend/.env` file.

--------------------------------------------------------------------------
CONFIGURATION (set these in backend/.env or your shell environment)
--------------------------------------------------------------------------
SMTP_HOST        e.g. smtp.gmail.com
SMTP_PORT        e.g. 587 (STARTTLS) or 465 (SSL)
SMTP_USERNAME    your SMTP account / email address
SMTP_PASSWORD    your SMTP password or app password
SMTP_USE_SSL     "true" to use SMTP_SSL on port 465 (default "false")
SMTP_FROM_EMAIL  the "From" address (defaults to SMTP_USERNAME)
SMTP_FROM_NAME   display name, e.g. "Smart Attendance System" (optional)

If SMTP_HOST / SMTP_USERNAME / SMTP_PASSWORD are not configured, the service
automatically runs in DRY-RUN mode: instead of failing, it writes each
generated email to backend/sent_emails/ as a .html file so the feature is
still fully testable end-to-end without real credentials. Once real SMTP
credentials are provided, emails are sent for real with zero code changes.
--------------------------------------------------------------------------
"""

import os
import smtplib
import ssl
import time
import html as html_lib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr
from datetime import datetime
from typing import Optional, List, Dict

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SENT_EMAILS_DIR = os.path.join(BACKEND_DIR, "sent_emails")
ENV_FILE_PATH = os.path.join(BACKEND_DIR, ".env")


def load_env_file(path: str = ENV_FILE_PATH) -> None:
    """Lightweight .env loader (no external dependency). Existing environment
    variables always take priority over values found in the file."""
    if not os.path.isfile(path):
        return
    try:
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, _, value = line.partition("=")
                key = key.strip()
                value = value.strip().strip('"').strip("'")
                if key and key not in os.environ:
                    os.environ[key] = value
    except Exception as e:
        print(f"[email_service] Warning: failed to read .env file: {e}")


def get_smtp_config() -> Dict:
    host = os.environ.get("SMTP_HOST", "").strip()
    username = os.environ.get("SMTP_USERNAME", "").strip()
    password = os.environ.get("SMTP_PASSWORD", "").strip()
    use_ssl = os.environ.get("SMTP_USE_SSL", "false").strip().lower() == "true"
    port_default = 465 if use_ssl else 587
    try:
        port = int(os.environ.get("SMTP_PORT", str(port_default)))
    except ValueError:
        port = port_default

    from_email = os.environ.get("SMTP_FROM_EMAIL", "").strip() or username
    from_name = os.environ.get("SMTP_FROM_NAME", "Smart Attendance System").strip()

    dry_run = not (host and username and password)

    return {
        "host": host,
        "port": port,
        "username": username,
        "password": password,
        "use_ssl": use_ssl,
        "from_email": from_email,
        "from_name": from_name,
        "dry_run": dry_run,
    }


def _save_dry_run_email(to_email: str, subject: str, html_body: str) -> str:
    os.makedirs(SENT_EMAILS_DIR, exist_ok=True)
    safe_to = "".join(c if c.isalnum() or c in "@._-" else "_" for c in to_email)
    filename = f"{int(time.time() * 1000)}_{safe_to}.html"
    filepath = os.path.join(SENT_EMAILS_DIR, filename)
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(f"<!-- To: {html_lib.escape(to_email)} -->\n")
        f.write(f"<!-- Subject: {html_lib.escape(subject)} -->\n")
        f.write(html_body)
    return filepath


def send_email(to_email: str, subject: str, html_body: str, text_body: Optional[str] = None):
    """Sends a single email. Returns (success: bool, detail: str)."""
    if not to_email or "@" not in to_email:
        return False, "Invalid or missing email address"

    config = get_smtp_config()

    if config["dry_run"]:
        try:
            filepath = _save_dry_run_email(to_email, subject, html_body)
            return True, f"DRY-RUN (SMTP not configured): saved to {os.path.basename(filepath)}"
        except Exception as e:
            return False, f"Dry-run save failed: {e}"

    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = formataddr((config["from_name"], config["from_email"]))
        msg["To"] = to_email

        if text_body:
            msg.attach(MIMEText(text_body, "plain"))
        msg.attach(MIMEText(html_body, "html"))

        if config["use_ssl"]:
            context = ssl.create_default_context()
            with smtplib.SMTP_SSL(config["host"], config["port"], context=context, timeout=20) as server:
                server.login(config["username"], config["password"])
                server.sendmail(config["from_email"], [to_email], msg.as_string())
        else:
            with smtplib.SMTP(config["host"], config["port"], timeout=20) as server:
                server.ehlo()
                server.starttls(context=ssl.create_default_context())
                server.ehlo()
                server.login(config["username"], config["password"])
                server.sendmail(config["from_email"], [to_email], msg.as_string())

        return True, "Sent"
    except Exception as e:
        return False, f"SMTP error: {e}"


def is_dry_run() -> bool:
    return get_smtp_config()["dry_run"]


# ---------------------------------------------------------------------------
# Report email templating
# ---------------------------------------------------------------------------

EVENT_TYPE_LABELS = {
    "phone_usage": "Cell Phone Usage",
    "drowsiness": "Drowsiness / Sleeping",
    "posture": "Poor Posture",
}


def _fmt_dt(dt: Optional[datetime], fmt: str = "%b %d, %Y %I:%M %p") -> str:
    return dt.strftime(fmt) if dt else "N/A"


def build_report_email(
    *,
    recipient_kind: str,  # "student" | "parent"
    student_name: str,
    usn: str,
    session_subject: str,
    session_section: str,
    session_type: str,
    teacher_username: str,
    start_time: Optional[datetime],
    end_time: Optional[datetime],
    attendance_status: str,  # "present" | "absent"
    events: List[Dict],  # list of {event_type, timestamp, details, duration}
) -> Dict[str, str]:
    """Builds the subject + HTML/text body for a single attendance & behaviour
    report email. Returns {"subject": ..., "html": ..., "text": ...}."""

    date_str = _fmt_dt(start_time, "%B %d, %Y")
    is_present = attendance_status == "present"
    status_color = "#10B981" if is_present else "#EF4444"
    status_label = "PRESENT" if is_present else "ABSENT"

    if recipient_kind == "parent":
        salutation = f"Dear Parent/Guardian of {html_lib.escape(student_name)},"
        intro = (
            f"This is an automated report regarding your ward's attendance and classroom "
            f"behaviour for the class session held on {html_lib.escape(date_str)}."
        )
        subject = f"Attendance & Behaviour Report for {student_name} — {session_subject} ({date_str})"
    else:
        salutation = f"Dear {html_lib.escape(student_name)},"
        intro = (
            f"Here is a summary of your attendance and classroom behaviour for the class "
            f"session held on {html_lib.escape(date_str)}."
        )
        subject = f"Your Attendance & Behaviour Report — {session_subject} ({date_str})"

    # Behaviour rows
    if events:
        event_rows = "".join(
            f"""
            <tr>
              <td style="padding:8px 10px;border-bottom:1px solid #E2E8F0;font-family:monospace;font-size:12px;color:#475569;">{_fmt_dt(e.get('timestamp'), '%I:%M %p')}</td>
              <td style="padding:8px 10px;border-bottom:1px solid #E2E8F0;font-size:13px;color:#1E293B;">{html_lib.escape(EVENT_TYPE_LABELS.get(e.get('event_type'), e.get('event_type') or 'Behaviour Alert'))}</td>
              <td style="padding:8px 10px;border-bottom:1px solid #E2E8F0;font-size:12px;color:#64748B;">{html_lib.escape(str(e.get('details') or '-'))}</td>
            </tr>"""
            for e in events
        )
        events_html = f"""
        <table style="width:100%;border-collapse:collapse;margin-top:8px;">
          <thead>
            <tr style="background:#B91C1C;color:#ffffff;">
              <th style="padding:8px 10px;text-align:left;font-size:12px;">Time</th>
              <th style="padding:8px 10px;text-align:left;font-size:12px;">Flagged Behaviour</th>
              <th style="padding:8px 10px;text-align:left;font-size:12px;">Details</th>
            </tr>
          </thead>
          <tbody>{event_rows}</tbody>
        </table>"""
        events_text = "\n".join(
            f"- {_fmt_dt(e.get('timestamp'), '%I:%M %p')} | "
            f"{EVENT_TYPE_LABELS.get(e.get('event_type'), e.get('event_type') or 'Behaviour Alert')} | "
            f"{e.get('details') or '-'}"
            for e in events
        )
    else:
        events_html = '<p style="font-size:13px;color:#16A34A;margin-top:8px;">No behaviour concerns were flagged during this session. Great job!</p>'
        events_text = "No behaviour concerns were flagged during this session."

    html_body = f"""
    <div style="font-family:Segoe UI, Arial, sans-serif;max-width:600px;margin:0 auto;background:#F8FAFC;padding:24px;">
      <div style="background:#0F172A;border-radius:12px 12px 0 0;padding:20px 24px;">
        <h2 style="color:#ffffff;margin:0;font-size:18px;">Smart Attendance &amp; Behaviour Monitoring System</h2>
        <p style="color:#94A3B8;margin:4px 0 0;font-size:12px;">Automated Class Session Report</p>
      </div>
      <div style="background:#ffffff;padding:24px;border:1px solid #E2E8F0;border-top:none;">
        <p style="font-size:14px;color:#1E293B;">{salutation}</p>
        <p style="font-size:13px;color:#475569;line-height:1.6;">{intro}</p>

        <table style="width:100%;border-collapse:collapse;margin:16px 0;background:#F8FAFC;border-radius:8px;overflow:hidden;">
          <tr><td style="padding:8px 12px;font-size:12px;color:#64748B;width:40%;">Student</td><td style="padding:8px 12px;font-size:13px;color:#1E293B;font-weight:600;">{html_lib.escape(student_name)} ({html_lib.escape(usn)})</td></tr>
          <tr style="background:#F1F5F9;"><td style="padding:8px 12px;font-size:12px;color:#64748B;">Subject / Section</td><td style="padding:8px 12px;font-size:13px;color:#1E293B;">{html_lib.escape(session_subject)} &middot; {html_lib.escape(session_section)}</td></tr>
          <tr><td style="padding:8px 12px;font-size:12px;color:#64748B;">Session Type</td><td style="padding:8px 12px;font-size:13px;color:#1E293B;">{html_lib.escape(session_type)}</td></tr>
          <tr style="background:#F1F5F9;"><td style="padding:8px 12px;font-size:12px;color:#64748B;">Teacher</td><td style="padding:8px 12px;font-size:13px;color:#1E293B;">{html_lib.escape(teacher_username)}</td></tr>
          <tr><td style="padding:8px 12px;font-size:12px;color:#64748B;">Class Time</td><td style="padding:8px 12px;font-size:13px;color:#1E293B;">{_fmt_dt(start_time)} &ndash; {_fmt_dt(end_time, '%I:%M %p')}</td></tr>
        </table>

        <div style="text-align:center;margin:20px 0;">
          <span style="display:inline-block;padding:8px 20px;border-radius:999px;background:{status_color}20;color:{status_color};font-weight:700;font-size:14px;letter-spacing:0.5px;border:1px solid {status_color}60;">
            ATTENDANCE: {status_label}
          </span>
        </div>

        <h3 style="font-size:14px;color:#1E293B;border-bottom:2px solid #E2E8F0;padding-bottom:6px;">Behaviour Alert Summary</h3>
        {events_html}

        <p style="font-size:11px;color:#94A3B8;margin-top:24px;border-top:1px solid #E2E8F0;padding-top:12px;">
          This is an automated notification from the Smart Attendance &amp; Behaviour Monitoring System.
          Please contact the class teacher directly for any questions or discrepancies.
        </p>
      </div>
    </div>
    """

    text_body = f"""{salutation}

{intro}

Student: {student_name} ({usn})
Subject / Section: {session_subject} / {session_section}
Session Type: {session_type}
Teacher: {teacher_username}
Class Time: {_fmt_dt(start_time)} - {_fmt_dt(end_time, '%I:%M %p')}

Attendance: {status_label}

Behaviour Alert Summary:
{events_text}

--
This is an automated notification from the Smart Attendance & Behaviour Monitoring System.
"""

    return {"subject": subject, "html": html_body, "text": text_body}
