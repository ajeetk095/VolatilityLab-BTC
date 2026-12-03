"""Contact form delivery through Gmail SMTP (app password). UI-free so it can be tested."""
from __future__ import annotations

import logging
import smtplib
import ssl
from dataclasses import dataclass
from email.message import EmailMessage

from . import config
from .security import clean_header, clean_text, is_valid_email

log = logging.getLogger(__name__)


@dataclass
class ContactResult:
    ok: bool
    message: str


def is_configured() -> bool:
    return bool(config.get_secret("GMAIL_ADDRESS") and config.get_secret("GMAIL_APP_PASSWORD"))


def validate(name: str, email: str, subject: str, message: str) -> str | None:
    """Return an error message, or None if the submission is acceptable."""
    if not all(x.strip() for x in (name, email, subject, message)):
        return "Please complete every field."
    if not is_valid_email(email):
        return "Please enter a valid email address."
    if len(message.strip()) < 15:
        return "Please write a message of at least 15 characters."
    return None


def build_message(sender: str, recipient: str, name: str, email: str, subject: str, body: str) -> EmailMessage:
    name, email, subject = clean_header(name, 120), clean_header(email, 254), clean_header(subject, 160)
    body = clean_text(body, 5000)
    msg = EmailMessage()
    msg["Subject"] = f"[VolatilityLab] {subject}"
    msg["From"] = sender
    msg["To"] = recipient
    msg["Reply-To"] = email
    msg.set_content(f"New message from the VolatilityLab contact form.\n\nName:  {name}\nEmail: {email}\n\n{body}\n")
    return msg


def send(name: str, email: str, subject: str, body: str) -> ContactResult:
    error = validate(name, email, subject, body)
    if error:
        return ContactResult(False, error)
    sender = config.get_secret("GMAIL_ADDRESS")
    password = config.get_secret("GMAIL_APP_PASSWORD").replace(" ", "")  # Google shows app passwords in groups of four
    recipient = config.get_secret("CONTACT_TO_EMAIL") or sender
    if not sender or not password:
        return ContactResult(False, "The contact form is not set up yet. Please try again later.")
    try:
        msg = build_message(sender, recipient, name, email, subject, body)
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=ssl.create_default_context(), timeout=20) as server:
            server.login(sender, password)
            server.send_message(msg)
    except smtplib.SMTPAuthenticationError:
        log.error("Gmail authentication failed: check GMAIL_ADDRESS / GMAIL_APP_PASSWORD")
        return ContactResult(False, "The message could not be delivered (mail server rejected the sign-in). Please try again later.")
    except (OSError, smtplib.SMTPException, ValueError) as exc:
        log.error("Contact delivery failed: %s", type(exc).__name__)
        return ContactResult(False, "The message could not be delivered. Please try again in a few minutes.")
    return ContactResult(True, "Thanks. Your message has been sent and I will reply by email.")
