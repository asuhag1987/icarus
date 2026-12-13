"""Read a complete, consented export of acquisition events. Return counts only."""
from collections import defaultdict
from datetime import datetime, timedelta, timezone
import re

from .evidence import Stop, need, nonempty


_FIELDS = {"job", "visitor", "session", "event", "at"}
_EVENTS = {"visit", "start", "continue", "return"}
_TIME = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}[T ][0-9]{2}:[0-9]{2}"
    r"(?::[0-9]{2}(?:\.[0-9]{1,6})?)?(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])"
)


def _time(value):
    need(isinstance(value, str) and _TIME.fullmatch(value),
         "Give a timestamp with a time zone, such as 2026-01-01T09:30:00Z.")
    try:
        # Python 3.10 accepts only three or six fractional second digits.
        value = re.sub(r"\.([0-9]+)", lambda m: "." + m[1].ljust(6, "0"), value)
        return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)
    except (ValueError, OverflowError):
        raise Stop("Invalid event or report time.") from None


def _advice(visits, starts, continued, returned, matured, matured_returned, *,
            min_hours, max_hours, require_continue):
    if not visits:
        return "No tagged visits. Verify distribution, the destination and tracking before judging demand."
    audience = "1 tagged visitor" if visits == 1 else f"{visits} tagged visitors"
    if not starts:
        return (f"No starts from {audience}. Check the promise and first action on the "
                "destination. Limited reach or broken tracking could explain the result.")
    summary = (f"{starts} of {audience} started and {continued} continued. "
               f"{returned} returned in the {min_hours}–{max_hours} hour window so far.")
    if not matured:
        return summary + " No starter has reached the end of the window. Wait before assessing return."
    summary += f" Of the {matured} observed for the full window, {matured_returned} returned."
    if matured < starts:
        wait = starts - matured
        wording = "window closes" if wait == 1 else "windows close"
        return summary + f" Recheck when the remaining {wait} {wording}."
    if require_continue and not continued:
        return summary + " Check the consequence and second action before seeking more traffic."
    if not returned:
        return summary + " Verify session matching and the reason to resume before repeating."
    return summary + " Check repeatability with a separate audience. Incremental growth remains unknown."


def summarize(rows, job, as_of, *, min_hours=24, max_hours=48, require_continue=True):
    """Count unique opaque visitor aliases within one tagged job.

    Supply all events through as_of. The first visit fixes the initial session.
    A start can share the visit timestamp. A continue must follow that start.
    A return is a later deliberate move in a different session, within the
    inclusive hour window after starting. By default a first-session continue
    must precede that return. Matured counts all starters observed for max_hours.
    """
    need(type(min_hours) is int and type(max_hours) is int
         and 0 <= min_hours < max_hours <= 24 * 365,
         "Provide an increasing return window in whole hours between 0 and 8760.")
    need(type(require_continue) is bool, "Specify whether to require a continuation.")
    lower, upper = timedelta(hours=min_hours), timedelta(hours=max_hours)
    need(isinstance(rows, list) and nonempty(job), "Supply an event list and job identifier.")
    now = _time(as_of)
    visitors = defaultdict(list)
    for row in rows:
        need(isinstance(row, dict) and row.keys() == _FIELDS and all(map(nonempty, row.values())),
             "Each event needs exactly job, visitor, session, event and at as nonempty strings.")
        need(all(re.fullmatch(r"[A-Za-z0-9_.:-]+", row[key]) for key in ("visitor", "session")),
             "Use opaque visitor and session aliases. Remove personal data first.")
        need(row["event"] in _EVENTS, "Unknown acquisition event.")
        at = _time(row["at"])
        need(at <= now, "The export contains events after the report time.")
        if row["job"] == job:
            visitors[row["visitor"]].append((at, row["event"], row["session"]))

    counts = dict(visits=0, starts=0, continued=0, returned=0, matured=0, matured_returned=0)
    for events in visitors.values():
        events.sort()
        first = next((at for at, event, _ in events if event == "visit"), None)
        if first is None:
            continue
        sessions = {s for at, event, s in events if event == "visit" and at == first}
        need(len(sessions) == 1, "Two sessions have the same first visit time. Resolve the tie.")
        initial = sessions.pop()
        counts["visits"] += 1
        start = next((at for at, event, s in events
                      if event == "start" and s == initial and at >= first), None)
        if start is None:
            continue
        counts["starts"] += 1
        mature = now - start >= upper
        counts["matured"] += int(mature)
        further = next((at for at, event, s in events
                        if event == "continue" and s == initial and at > start), None)
        counts["continued"] += int(further is not None)
        if require_continue and further is None:
            continue
        after = further if require_continue else start
        if any(event == "return" and s != initial and at > after and lower <= at - start <= upper
               for at, event, s in events):
            counts["returned"] += 1
            counts["matured_returned"] += int(mature)

    advice = _advice(**counts, min_hours=min_hours, max_hours=max_hours,
                     require_continue=require_continue)
    return dict(counts, recommendation=advice)
