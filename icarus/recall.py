"""Private founder claims for the portfolio and critic. Never use as web input."""
from datetime import date

from .evidence import Stop, need, nonempty, public_text, read


def _day(value):
    try:
        day = date.fromisoformat(value)
    except (TypeError, ValueError):
        raise Stop("Use YYYY-MM-DD for founder note dates.") from None
    need(day.isoformat() == value, "Use YYYY-MM-DD for founder note dates.")
    return day


def load_notes(path, today):
    """Read up to 12 private notes in file order. A None path means no notes.

    Each JSON array entry has a date, source (160 characters max), claim (800
    max) and optional expires (last valid day). All dates use YYYY-MM-DD.
    Validate the entire file, including entries that have expired.
    """
    today = _day(today)
    if path is None:
        return []
    try:
        notes = read(path)
    except (OSError, TypeError, ValueError, RecursionError):
        raise Stop("Cannot read founder notes. Supply a UTF-8 JSON file.") from None
    need(isinstance(notes, list) and len(notes) <= 12, "Supply an array of up to 12 founder notes.")
    active = []
    for note in notes:
        need(isinstance(note, dict) and {"date", "source", "claim"} <= note.keys()
             <= {"date", "source", "claim", "expires"},
             "Each founder note needs date, source, claim and optionally expires.")
        for key, limit in (("source", 160), ("claim", 800)):
            need(nonempty(note[key]) and len(note[key]) <= limit,
                 f"Supply a founder note {key} of up to {limit} characters.")
            try:
                note[key].encode("utf-8")
            except UnicodeEncodeError:
                raise Stop("Use valid Unicode in founder notes.") from None
        issued = _day(note["date"])
        need(issued <= today, "A founder note cannot be dated in the future.")
        expires = _day(note["expires"]) if "expires" in note else date.max
        need(expires >= issued, "A founder note cannot expire before its date.")
        public_text(note)
        if today <= expires:
            active.append(note)
    return active
