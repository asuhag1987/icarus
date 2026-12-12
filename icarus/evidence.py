"""Small file contracts, arithmetic and provenance checks."""
import hashlib
import json
import math
import re
from decimal import Decimal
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


def load_case(path, selected=None):
    src = read(path)
    need(isinstance(src, dict), "Expected a JSON object.")
    if "cases" in src:
        need(selected and isinstance(src["cases"], list), "Choose one case with --case.")
        matches = [c for c in src["cases"] if isinstance(c, dict) and c.get("id") == selected]
        need(len(matches) == 1, "Case missing or duplicated.")
        case = dict(matches[0], common_brief=src.get("common_brief", ""))
    else:
        case = src
        need(selected is None or selected == case.get("id"), "Wrong case ID.")
    need(all(nonempty(case.get(k)) for k in ("id", "task", "facts")), "Case needs id, task and facts.")
    # Keep unrelated cases, harness notes and answer keys out of the model input.
    case = {k: case[k] for k in ("id", "task", "facts", "common_brief", "data", "sources",
            "observed_at", "gaps", "replaces", "prior_decision") if k in case}
    validate_sources(case.get("sources", []))
    return public_text(case)


def number(value):
    need(type(value) in (float, int) and math.isfinite(value) and 0 <= value < 1e12,
         "Expected a finite, nonnegative number.")
    return Decimal(str(value))


def calculations(case):
    data = case.get("data")
    if not isinstance(data, dict) or not all(k in data for k in
            ("options", "released_cash_usd", "founder_minutes", "contribution_per_payer_usd")):
        return []
    cash, minutes, value = (number(data[k]) for k in
                             ("released_cash_usd", "founder_minutes", "contribution_per_payer_usd"))
    need(isinstance(data["options"], list), "Options must be a list.")
    rows, seen = [], set()
    for item in data["options"]:
        need(isinstance(item, dict) and nonempty(item.get("id")) and item["id"] not in seen,
             "Expected a unique option ID.")
        seen.add(item["id"])
        fee, effort, payers = (number(item.get(k)) for k in ("cash_usd", "minutes", "payers"))
        rows.append({"id": item["id"], "fits_limits": fee <= cash and effort <= minutes,
                     "conditional_net_usd": str(value * payers - fee)})
    return rows


def packet(case):
    payload = {"assignment": case}
    rows = calculations(case)
    if rows:
        payload["base_math"] = rows
        payload["math_limits"] = ("Payers times unit contribution less cash. Only valid as a forecast "
             "if payers are incremental and inputs current. Check the facts before relying on it. "
             "Consider later benefits separately. A combined option is its own total.")
    return payload
