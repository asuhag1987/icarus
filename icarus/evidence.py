"""Shared file, source and provenance checks."""
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlsplit


class Stop(Exception):
    """Only display safe, application-generated diagnostics."""


def encode(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, ensure_ascii=False, indent=2)


def digest(value):
    return hashlib.sha256(encode(value).encode()).hexdigest()


def need(condition, message):
    if not condition:
        raise Stop(message)


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def public_text(value):
    text = encode(value)
    need(len(text) < 100_000, "Input too large. Supply a shorter public brief.")
    need(not re.search(r'(?i)sk-[a-z0-9_-]{15,}|-----BEGIN [^"]*PRIVATE KEY|bearer\s+\S{10,}|'
                       r'"(?:api[_-]?key|access[_-]?token|password|secret)"\s*:', text),
         "Possible credential in input or output. Remove it first.")
    return value


def read(path):
    p = Path(path)
    need(p.stat().st_size <= 2_000_000, "File exceeds 2 MB.")
    return json.loads(p.read_text(encoding="utf-8"))


def valid_url(url):
    need(nonempty(url) and not re.search(r'[\s<>\\]', url), "Malformed source URL.")
    parts = urlsplit(url)
    need(parts.scheme in ("https", "http") and parts.hostname and not parts.username
         and not parts.password, "Invalid source URL.")
    need(not re.search(r'(?i)[?&](?:token|access_token|api_key|key|signature|sig)=', url),
         "Remove sensitive URL parameters.")
    return url


def validate_sources(sources):
    need(isinstance(sources, list), "Sources must be a list.")
    ids, urls = set(), set()
    for s in sources:
        need(isinstance(s, dict) and nonempty(s.get("id")) and nonempty(s.get("claim")),
             "Each source needs an ID and claim.")
        url = valid_url(s.get("url"))
        need(s["id"] not in ids and url not in urls, "Duplicate source ID or URL.")
        ids.add(s["id"])
        urls.add(url)
    return ids
