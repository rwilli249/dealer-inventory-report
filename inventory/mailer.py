"""Optional weekly email. Sent only with email.enabled: true, recipients, and SMTP settings.

SMTP settings come from environment variables so no password lives in the repo:
  SMTP_HOST, SMTP_PORT (default 587), SMTP_USER, SMTP_PASSWORD, SMTP_FROM (default SMTP_USER)
"""
from __future__ import annotations

import os
import smtplib
from email.message import EmailMessage
from pathlib import Path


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
    host = os.environ.get("SMTP_HOST")
    if not host:
        log("Email is on, but SMTP_HOST is not set, so nothing was sent. Add the SMTP settings to send.")
        return False
    user = os.environ.get("SMTP_USER")
    sender = os.environ.get("SMTP_FROM") or user
    msg = EmailMessage()
    msg["Subject"] = (email.get("subject") or "Dealer inventory report - {date}").format(date=run_date)
    msg["From"] = sender
    msg["To"] = ", ".join(recipients)
    msg.set_content(summary_text)
    msg.add_attachment(attachment.read_bytes(), maintype="application",
                       subtype="vnd.openxmlformats-officedocument.spreadsheetml.sheet", filename=attachment.name)
    with smtplib.SMTP(host, int(os.environ.get("SMTP_PORT", "587"))) as s:
        s.starttls()
        if user:
            s.login(user, os.environ.get("SMTP_PASSWORD", ""))
        s.send_message(msg)
    log(f"Emailed {attachment.name} to {len(recipients)} recipient(s).")
    return True
