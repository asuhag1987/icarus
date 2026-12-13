"""FOG first-users-hunter excerpts. Apache-2.0, Copyright 2026 swanbase.
https://github.com/tns-research/fog-agents/tree/d3d0c734295cd5c2e399f0916b60a28d12021f08/agents/first-users-hunter/scripts

Modified for Icarus. Only the pure checks from fuh_lib.py, candidates.py
and verify_people.py remain. Imports combined. No filesystem or CLI code.
"""
from datetime import date, datetime
import html
import re
from typing import Any, Dict, List, Optional
import unicodedata


def parse_day(value: Any) -> Optional[date]:
    try:
        return datetime.strptime(str(value or "").strip()[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


QUOTES = {
    "\u2018": "'", "\u2019": "'", "\u201a": "'", "\u2032": "'", "\u00b4": "'",
    "\u201c": '"', "\u201d": '"', "\u201e": '"', "\u00ab": '"', "\u00bb": '"',
    "\u00a0": " ", "\u202f": " ", "\u2009": " ", "\u00ad": "",
    "\u2014": "-", "\u2013": "-", "\u2010": "-", "\u2011": "-",
}


def norm_text(text: str) -> str:
    """Case, quotes, dashes, entities and whitespace folded, accents kept."""
    text = html.unescape(text or "")
    text = unicodedata.normalize("NFKC", text)
    for a, b in QUOTES.items():
        text = text.replace(a, b)
    text = text.casefold()
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def person_key(network: str, handle: str) -> str:
    return f"{(network or '').strip().lower()}:{(handle or '').strip().lower().lstrip('@')}"


class UnionFind:
    def __init__(self) -> None:
        self.parent: Dict[str, str] = {}

    def find(self, x: str) -> str:
        self.parent.setdefault(x, x)
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: str, b: str) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[max(ra, rb)] = min(ra, rb)


def window_check(s: Dict[str, Any], rule: Dict[str, Any], today) -> Optional[str]:
    d = parse_day(s.get("date"))
    if not d:
        return "no date"
    age = (today - d).days
    if age < 0:
        ahead = -age
        if s.get("signal_type") == "event" and ahead <= rule.get("future_horizon_days", 0):
            return None
        return f"dated {ahead} day(s) ahead"
    if age > rule["max_age_days"]:
        return f"stale: {age} days old, max {rule['max_age_days']} for {s.get('signal_type')}"
    return None


URL_RE = re.compile(r"(https?://|www\.)\S+|\b[a-z0-9-]+\.(com|io|co|fr|ai|app|dev|net|org)/\S*", re.I)
TOKEN_RE = re.compile(r"\{\{\s*([a-z_]+)\s*\}\}|<[a-z_ ]{3,30}>|\[(?:name|first name|company|link)\]", re.I)
DASHES = ("\u2014", "\u2013")


def links_in(text: str) -> int:
    return len(URL_RE.findall(text or ""))


def touch_problems(t: Dict[str, Any], limits: Dict[str, Any], first: bool) -> List[str]:
    out = []
    text = t.get("text") or ""
    ch = t.get("channel", "")
    lim = limits.get(ch, {})
    max_chars = lim.get("max_chars")
    if ch == "reply_in_thread" and t.get("network") == "x":
        max_chars = lim.get("max_chars_x", max_chars)
    if max_chars and len(text) > max_chars:
        out.append(f"{len(text)} characters, max {max_chars} for {ch}" + (" on x" if t.get("network") == "x" else ""))
    if lim.get("max_words") and len(text.split()) > lim["max_words"]:
        out.append(f"{len(text.split())} words, max {lim['max_words']} for {ch}")
    n_links = links_in(text)
    max_links = lim.get("max_links", 0) if first else limits.get("second_touch_max_links", 1)
    if n_links > max_links:
        out.append(f"{n_links} link(s), max {max_links} in the {'first' if first else 'second'} touch")
    for m in TOKEN_RE.finditer(text):
        if (m.group(1) or "").lower() != "sender_first_name":
            out.append(f"placeholder left: {m.group(0)}")
    if any(d in text for d in DASHES):
        out.append("em or en dash")
    return out
