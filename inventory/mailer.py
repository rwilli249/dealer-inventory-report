"""Optional weekly email. Sent only with email.enabled: true, recipients, and SMTP settings.

SMTP settings come from environment variables so no password lives in the repo:
  SMTP_HOST, SMTP_PORT (default 587), SMTP_USER, SMTP_PASSWORD, SMTP_FROM (default SMTP_USER)
"""
from __future__ import annotations

import os
import re
import smtplib
from email.message import EmailMessage
from pathlib import Path


def _setting(name: str) -> str:
    """Read an SMTP secret, forgiving common paste mistakes: spaces, quotes, or the whole
    'SMTP_PORT=587' line pasted as the value."""
    v = (os.environ.get(name) or "").strip().strip('"').strip("'").strip()
    m = re.match(r"^\s*" + name + r"\s*[=:]\s*(.*)$", v, re.I)
    if m:
        v = m.group(1).strip().strip('"').strip("'").strip()
    return v


def _port(log) -> int:
    raw = _setting("SMTP_PORT")
    if not raw:
        return 587
    if raw.isdigit():
        return int(raw)
    log("::warning::SMTP_PORT is not a number, so 587 was used. Set the SMTP_PORT secret to just: 587")
    return 587


def send(cfg: dict, attachment: Path, run_date: str, summary_text: str, log=print) -> bool:
    email = (cfg or {}).get("email") or {}
    recipients = [r for r in (email.get("recipients") or []) if r]
    test_to = os.environ.get("EMAIL_TEST_TO", "").strip()
    if test_to:  # one-off test send to a single address, even while the weekly email is off
        recipients, email = [test_to], {**email, "enabled": True}
        log(f"Test send: only to {test_to}.")
    if not email.get("enabled") or not recipients:
        log("Email is off (email.enabled is false or no recipients), so nothing was sent.")
        return False
    host = _setting("SMTP_HOST")
    if not host:
        log("Email is on, but SMTP_HOST is not set, so nothing was sent. Add the SMTP settings to send.")
        return False
    user = _setting("SMTP_USER")
    sender = _setting("SMTP_FROM") or user
    password = _setting("SMTP_PASSWORD").replace(" ", "")  # Google shows app passwords in groups of 4
    msg = EmailMessage()
    msg["Subject"] = (email.get("subject") or "Dealer inventory report - {date}").format(date=run_date)
    msg["From"] = sender
    msg["To"] = ", ".join(recipients)
    msg.set_content(summary_text)
    msg.add_attachment(attachment.read_bytes(), maintype="application",
                       subtype="vnd.openxmlformats-officedocument.spreadsheetml.sheet", filename=attachment.name)
    try:
        with smtplib.SMTP(host, _port(log), timeout=60) as s:
            s.starttls()
            if user:
                s.login(user, password)
            s.send_message(msg)
    except smtplib.SMTPAuthenticationError:
        log("::error::Gmail refused the sign-in. Check that SMTP_USER is the full Gmail address and "
            "SMTP_PASSWORD is the 16-letter app password (not the normal Gmail password).")
        return False
    except (OSError, smtplib.SMTPException) as e:
        log(f"::error::Email was not sent: {type(e).__name__}: {e}. Check that SMTP_HOST is smtp.gmail.com "
            "and SMTP_PORT is 587.")
        return False
    log(f"Emailed {attachment.name} to {len(recipients)} recipient(s).")
    return True
