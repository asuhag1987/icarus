"""One plain-text SMTP submission. The caller owns approval and duplicate prevention."""
from email import policy
from email.message import EmailMessage
from email.utils import formatdate
from hashlib import sha256
import os
import re
import smtplib
import ssl

from .evidence import Stop, digest, need, nonempty, public_text


def _host(value):
    return nonempty(value) and len(value) <= 253 and all(
        re.fullmatch(r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?", part)
        for part in value.split("."))


def _address(value):
    need(nonempty(value) and len(value) <= 254, "Expected one plain email address.")
    local, _, domain = value.partition("@")
    need(len(local) <= 64 and re.fullmatch(r"[a-zA-Z0-9_+-]+(?:\.[a-zA-Z0-9_+-]+)*", local)
         and "." in domain and _host(domain), "Expected one plain email address.")


def build_message(sender, recipient, subject, body, job):
    """Produce a reviewable message with a stable ID for the exact job and contents."""
    _address(sender)
    _address(recipient)
    need(nonempty(job) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,79}", job),
         "Invalid job identifier.")
    need(nonempty(subject) and len(subject) <= 500 and subject.isprintable(),
         "Expected a single-line subject.")
    need(nonempty(body) and "\0" not in body, "Expected a plain-text message.")
    fields = public_text([sender, recipient, subject, body, job])
    try:
        message = EmailMessage(policy=policy.SMTP)
        message["From"] = sender
        message["To"] = recipient
        message["Subject"] = subject
        message["Date"] = formatdate(usegmt=True)
        message["Message-ID"] = f"<{digest(fields)}@{sender.split('@')[1]}>"
        message.set_content(body, charset="utf-8", cte="base64")
        message._icarus_stamp = sha256(message.as_bytes()).digest()
    except (TypeError, ValueError):
        raise Stop("Cannot encode this email.") from None
    need(str(message["Subject"]) == subject, "Use plain text in the subject.")
    return message


def deliver(message, *, smtp_factory=None):
    """Submit once over verified TLS. SMTP acceptance does not establish delivery."""
    try:
        unchanged = (isinstance(message, EmailMessage) and
                     getattr(message, "_icarus_stamp", None) == sha256(message.as_bytes()).digest())
    except Exception:
        unchanged = False
    need(unchanged, "Rebuild the exact approved message before submitting.")
    host = os.getenv("ICARUS_SMTP_HOST")
    user = os.getenv("ICARUS_SMTP_USER")
    password = os.getenv("ICARUS_SMTP_PASSWORD")
    need(_host(host) and nonempty(user) and nonempty(password),
         "Configure ICARUS_SMTP_HOST, ICARUS_SMTP_USER and ICARUS_SMTP_PASSWORD locally.")
    connect = smtplib.SMTP_SSL if smtp_factory is None else smtp_factory
    accepted = False
    try:
        with connect(host, 465, timeout=20, context=ssl.create_default_context()) as client:
            client.login(user, password)
            refused = client.send_message(message, from_addr=str(message["From"]),
                                          to_addrs=[str(message["To"])])
            accepted = isinstance(refused, dict) and not refused
    except Exception:
        # Failure during QUIT cannot undo an already confirmed submission.
        pass
    need(accepted, "SMTP submission unconfirmed. Check the account before any retry.")
    return str(message["Message-ID"])
