"""
Email notification service.
Uses smtplib with Gmail SMTP (TLS) and an App Password to send
scan-completion alerts to the user who initiated the scan.
"""

from __future__ import annotations

import logging
import smtplib
import threading
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Optional

logger = logging.getLogger(__name__)

# ── Sender credentials ──────────────────────────────────────────────────────
SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 587
SENDER_EMAIL = "lzerovictim4@gmail.com"
SENDER_APP_PASSWORD = "wpfl jwnr dyox opzr"


# ── HTML e-mail templates ────────────────────────────────────────────────────

def _build_success_html(scan_name: str, target: str, summary: dict) -> str:
    severity = summary.get("severity_counts", {})
    findings = summary.get("findings_count", 0)
    assets = summary.get("assets_count", 0)
    errors = summary.get("errors_count", 0)

    critical = severity.get("critical", 0)
    high = severity.get("high", 0)
    medium = severity.get("medium", 0)
    low = severity.get("low", 0)
    info = severity.get("info", 0)

    badge_color = "#22c55e"  # green
    if critical > 0:
        badge_color = "#ef4444"  # red
    elif high > 0:
        badge_color = "#f97316"  # orange
    elif medium > 0:
        badge_color = "#eab308"  # yellow

    return f"""
<!DOCTYPE html>
<html>
<head>
  <meta charset="UTF-8">
  <style>
    body {{ font-family: 'Segoe UI', Arial, sans-serif; background: #0f172a; color: #e2e8f0; margin: 0; padding: 0; }}
    .wrapper {{ max-width: 600px; margin: 32px auto; background: #1e293b; border-radius: 12px; overflow: hidden; }}
    .header {{ background: linear-gradient(135deg, #6366f1, #8b5cf6); padding: 32px 28px; text-align: center; }}
    .header h1 {{ margin: 0; font-size: 24px; color: #fff; letter-spacing: 0.5px; }}
    .header p  {{ margin: 8px 0 0; color: #c4b5fd; font-size: 14px; }}
    .body {{ padding: 28px; }}
    .status-badge {{ display: inline-block; padding: 6px 16px; border-radius: 99px;
                     background: {badge_color}22; color: {badge_color};
                     font-weight: 700; font-size: 13px; border: 1px solid {badge_color}; margin-bottom: 20px; }}
    .info-row {{ display: flex; justify-content: space-between; margin-bottom: 8px;
                 padding: 10px 14px; background: #0f172a; border-radius: 8px; font-size: 14px; }}
    .info-row .label {{ color: #94a3b8; }}
    .info-row .value {{ color: #f8fafc; font-weight: 600; }}
    .grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; margin: 20px 0; }}
    .stat {{ background: #0f172a; border-radius: 8px; padding: 14px 10px; text-align: center; }}
    .stat .num {{ font-size: 26px; font-weight: 800; }}
    .stat .lbl {{ font-size: 11px; color: #64748b; margin-top: 4px; text-transform: uppercase; letter-spacing: 0.5px; }}
    .sev-row {{ display: flex; justify-content: space-between; align-items: center;
                padding: 6px 14px; border-radius: 6px; margin-bottom: 6px; background: #0f172a; }}
    .sev-critical {{ color: #ef4444; }} .sev-high {{ color: #f97316; }}
    .sev-medium   {{ color: #eab308; }} .sev-low  {{ color: #22c55e; }}
    .sev-info     {{ color: #64748b; }}
    .footer {{ text-align: center; padding: 18px; background: #0f172a; font-size: 12px; color: #475569; }}
  </style>
</head>
<body>
<div class="wrapper">
  <div class="header">
    <h1>✅ Scan Completed</h1>
    <p>Your security scan has finished successfully</p>
  </div>
  <div class="body">
    <div class="status-badge">COMPLETED</div>

    <div class="info-row"><span class="label">Scan Name</span><span class="value">{scan_name}</span></div>
    <div class="info-row"><span class="label">Target</span><span class="value">{target}</span></div>

    <div class="grid">
      <div class="stat"><div class="num" style="color:#6366f1">{findings}</div><div class="lbl">Findings</div></div>
      <div class="stat"><div class="num" style="color:#22c55e">{assets}</div><div class="lbl">Assets</div></div>
      <div class="stat"><div class="num" style="color:#f97316">{errors}</div><div class="lbl">Errors</div></div>
    </div>

    <p style="color:#94a3b8; font-size:13px; margin-bottom:8px;">Severity Breakdown</p>
    <div class="sev-row"><span class="sev-critical">● Critical</span><strong>{critical}</strong></div>
    <div class="sev-row"><span class="sev-high">● High</span><strong>{high}</strong></div>
    <div class="sev-row"><span class="sev-medium">● Medium</span><strong>{medium}</strong></div>
    <div class="sev-row"><span class="sev-low">● Low</span><strong>{low}</strong></div>
    <div class="sev-row"><span class="sev-info">● Info</span><strong>{info}</strong></div>
  </div>
  <div class="footer">Security Dashboard &bull; Automated Notification</div>
</div>
</body>
</html>
"""


def _build_failure_html(scan_name: str, target: str, error_message: Optional[str]) -> str:
    error_text = error_message or "Unknown error"
    return f"""
<!DOCTYPE html>
<html>
<head>
  <meta charset="UTF-8">
  <style>
    body {{ font-family: 'Segoe UI', Arial, sans-serif; background: #0f172a; color: #e2e8f0; margin: 0; padding: 0; }}
    .wrapper {{ max-width: 600px; margin: 32px auto; background: #1e293b; border-radius: 12px; overflow: hidden; }}
    .header {{ background: linear-gradient(135deg, #ef4444, #b91c1c); padding: 32px 28px; text-align: center; }}
    .header h1 {{ margin: 0; font-size: 24px; color: #fff; }}
    .header p  {{ margin: 8px 0 0; color: #fca5a5; font-size: 14px; }}
    .body {{ padding: 28px; }}
    .info-row {{ display: flex; justify-content: space-between; margin-bottom: 8px;
                 padding: 10px 14px; background: #0f172a; border-radius: 8px; font-size: 14px; }}
    .info-row .label {{ color: #94a3b8; }}
    .info-row .value {{ color: #f8fafc; font-weight: 600; }}
    .error-box {{ background: #450a0a; border: 1px solid #ef4444; border-radius: 8px;
                  padding: 14px; margin-top: 18px; font-size: 13px; color: #fca5a5; word-break: break-word; }}
    .footer {{ text-align: center; padding: 18px; background: #0f172a; font-size: 12px; color: #475569; }}
  </style>
</head>
<body>
<div class="wrapper">
  <div class="header">
    <h1>❌ Scan Failed</h1>
    <p>Your security scan encountered an error</p>
  </div>
  <div class="body">
    <div class="info-row"><span class="label">Scan Name</span><span class="value">{scan_name}</span></div>
    <div class="info-row"><span class="label">Target</span><span class="value">{target}</span></div>
    <div class="error-box"><strong>Error:</strong> {error_text}</div>
  </div>
  <div class="footer">Security Dashboard &bull; Automated Notification</div>
</div>
</body>
</html>
"""


# ── Core send function ───────────────────────────────────────────────────────

def _send_email(to_email: str, subject: str, html_body: str) -> None:
    """Send an HTML email via Gmail SMTP.
    Tries port 587 (STARTTLS) first; falls back to port 465 (SSL) automatically.
    Runs synchronously — call via _fire_and_forget for non-blocking use.
    """
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = SENDER_EMAIL
    msg["To"] = to_email
    msg.attach(MIMEText(html_body, "html", "utf-8"))
    raw = msg.as_string()

    # ── Attempt 1: port 587 STARTTLS ────────────────────────────────────────
    try:
        with smtplib.SMTP(SMTP_HOST, 587, timeout=15) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(SENDER_EMAIL, SENDER_APP_PASSWORD)
            server.sendmail(SENDER_EMAIL, to_email, raw)
        logger.info("Scan notification email sent to %s (port 587)", to_email)
        return
    except OSError as e:
        logger.warning("Port 587 unreachable (%s), trying port 465 ...", e)
    except Exception as e:
        logger.error("Failed to send email via port 587: %s", e)
        return

    # ── Attempt 2: port 465 SSL ─────────────────────────────────────────────
    try:
        with smtplib.SMTP_SSL(SMTP_HOST, 465, timeout=15) as server:
            server.ehlo()
            server.login(SENDER_EMAIL, SENDER_APP_PASSWORD)
            server.sendmail(SENDER_EMAIL, to_email, raw)
        logger.info("Scan notification email sent to %s (port 465)", to_email)
    except Exception as e:
        logger.error("Failed to send email via port 465: %s", e)


def _fire_and_forget(to_email: str, subject: str, html_body: str) -> None:
    """Send the email in a background daemon thread so it never blocks the scan pipeline."""
    t = threading.Thread(
        target=_send_email,
        args=(to_email, subject, html_body),
        daemon=True,
        name="email-notifier",
    )
    t.start()


# ── Public API ───────────────────────────────────────────────────────────────

def notify_scan_completed(
    to_email: str,
    scan_name: str,
    target: str,
    summary: dict,
) -> None:
    """Send a 'Scan Completed' notification email (non-blocking)."""
    if not to_email:
        return
    subject = f"✅ Scan Completed: {scan_name}"
    html = _build_success_html(scan_name, target, summary)
    _fire_and_forget(to_email, subject, html)


def notify_scan_failed(
    to_email: str,
    scan_name: str,
    target: str,
    error_message: Optional[str] = None,
) -> None:
    """Send a 'Scan Failed' notification email (non-blocking)."""
    if not to_email:
        return
    subject = f"❌ Scan Failed: {scan_name}"
    html = _build_failure_html(scan_name, target, error_message)
    _fire_and_forget(to_email, subject, html)
