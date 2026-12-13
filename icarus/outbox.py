"""Build a single editable plain-text draft entirely offline."""
from email import policy
from email.message import EmailMessage
import re

from .delivery import _address
from .evidence import Stop, need, nonempty, public_text


_PLACEHOLDER = re.compile(
    r"[{}]|\[[^\[\]\r\n]*\](?!\()|<[\w ._-]+>|\*\|\w+\|\*"
    r"|%(?![0-9a-f]{2})[a-z_]\w*%|\$[a-z_]\w*"
    r"|\b(?:tbd|todo|placeholder|insert[_ -](?:url|link|name|address))\b"
    r"|\bexample\.(?:com|net|org)\b|(?<=\w)\.(?:example|invalid|test|localhost)\b",
    re.I)


def validate_copy(subject: str, body: str):
    need(nonempty(subject) and len(subject) <= 500 and subject.isprintable()
         and subject == subject.strip() and not re.search(r"=\?.+\?=", subject),
         "Expected a single-line plain-text subject.")
    need(nonempty(body) and not re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]", body),
         "Expected a plain-text message.")
    fields = public_text([subject, body])
    need(not any(_PLACEHOLDER.search(field) for field in fields),
         "Replace all draft placeholders before export.")


def draft_bytes(to: str, subject: str, body: str) -> bytes:
    """Return an unsent .eml for review. Raise Stop on incomplete or unsafe input."""
    _address(to)
    need(not _PLACEHOLDER.search(to), "Replace all draft placeholders before export.")
    validate_copy(subject,body)
    try:
        message = EmailMessage(policy=policy.SMTP)
        message["X-Unsent"] = "1"
        message["To"] = to
        message["Subject"] = subject
        message.set_content(body, charset="utf-8", cte="base64")
        return message.as_bytes()
    except (TypeError, ValueError):
        raise Stop("Cannot encode this email draft.") from None
