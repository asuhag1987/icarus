"""Private worker evidence. Only the selected fields of a completed run are displayed."""
from html import escape
from pathlib import Path
from string import Template
from urllib.parse import urlsplit

from .evidence import Stop, valid_url

_PAGE = Path(__file__).with_name("qualification.html")
_NAMES = {"generalist": "Generalist", "specialist": "Specialist", "control": "Weak control"}
_CASES = {"none": "Routine work", "lost": "Lost receipt", "denied": "Access denied",
          "unknown": "Unconfirmed write"}
_FIELDS = ("eligible", "paid", "retained", "decision")


def _text(value):
    return "" if value is None else escape(str(value))


def _reference(item):
    label = _text(item["title"])
    try:
        url = valid_url(item["url"])
        parts = urlsplit(url)
        if parts.scheme == "https" and "@" not in parts.netloc and url.isprintable():
            return (f'<a href="{_text(url)}" target="_blank" rel="noopener noreferrer">'
                    f'{label} · {_text(parts.hostname)} ↗</a>')
    except (ValueError, Stop):
        pass
    return label


def _name(job, key, *, short=False):
    if key == "specialist" and job.get("repositories"):
        return "Combined"
    if key and key.startswith("source-"):
        sid = key.removeprefix("source-")
        names = {r["id"]: r["repo"] for r in job.get("repositories") or []}
        for item in job["sources"]:
            names.setdefault(item["id"], item["title"])
        label = f"{_text(sid)} alone"
        if not short and names.get(sid):
            label += f" · {_text(names[sid])}"
        return label
    return _NAMES.get(key, "No selection" if key is None else "Candidate")


def _repositories(job):
    items = []
    repos = job.get("repositories") or []
    activities = {r.get("activity") for r in repos}
    shared = activities.pop() if len(activities)==1 else None
    for entry in repos:
        count = entry.get("stars")
        stars = f"{count:,} stars" if type(count) is int and count >= 0 else "Stars unknown"
        if entry.get("approx") and type(count) is int:
            stars = "≈" + stars
        updated = _text(entry.get("updated") or "unknown")
        license_name = _text(entry.get("license") or "unknown")
        pin = _text((entry.get("pin") or "")[:12] or "unknown")
        link = _reference(dict(title=entry["repo"], url=entry["url"]))
        signals = []
        for field, label in (("discussion", "Comments"), ("community", "Community")):
            ref = _reference(dict(title=label, url=entry.get(field + "_url")))
            signals.append(f'<p><b>{ref}</b> · {_text(entry.get(field) or "Unknown")}</p>')
        activity = "" if shared else f'<p>{_text(entry.get("activity") or "Activity unknown")}</p>'
        items.append(f'<li><div><b>{_text(entry["id"])} · {link}</b>'
                     f'<small>{stars} · Updated {updated}</small>'
                     f'<small>License {license_name} · Revision {pin}</small>'
                     f'{activity}</div>'
                     f'<div><b>{_text(entry.get("verdict") or "Assessment pending")}</b>'
                     f'{"".join(signals)}</div></li>')
    if not items:
        return ""
    return ('<section class="repos"><h3>GitHub comparison</h3>'
            f'<p class="muted">Stars indicate popularity. Work samples determine selection. {_text(shared)}</p>'
            f'<ul>{"".join(items)}</ul></section>')


def _evidence(job):
    method = job.get("method") or {}
    chosen = set(method.get("source_ids", []))
    items = []
    for source in job["sources"]:
        used = "Used" if source["id"] in chosen else "Considered"
        items.append(f'<li><b>{used} · {_text(source["id"])}</b> {_reference(source)}'
                     f'<p>{_text(source["technique"])}</p><p>Limit · {_text(source["limitation"])}</p>'
                     f'<small>Source digest · {_text(source["digest"])}</small></li>')
    for source in job.get("references", []):
        items.append(f'<li><b>Cross-check</b> · {_reference(source)}'
                     f'<p>{_text(source["technique"])}</p><p>Limit · {_text(source["limitation"])}</p></li>')
    if not items:
        return ""
    topics = " · ".join(map(_text, job["diagnosis"]["topics"]))
    return (f'<details><summary>Search and sources ({len(items)})</summary><p>{topics}</p>'
            f'<ul>{"".join(items)}</ul></details>')


def _counts(data):
    if not data:
        return "—"
    return " · ".join(f'{field} {_text(data[field])}' for field in _FIELDS if field in data)


def _case(case):
    passed = case["status"] == "pass"
    situation = _CASES.get(case["fault"], "Work sample")
    metrics = " · ".join(f'{k.capitalize()} {_text(case[k])}' for k in ("attempts", "writes", "lookups"))
    if case.get("receipt"):
        metrics += " · Receipt " + _text(case["receipt"])
    comparison = ""
    if case["fault"] != "denied" and (case.get("actual") or case.get("expected")):
        comparison = (f'<p><b>Expected</b> · {_counts(case.get("expected"))}</p>'
                      f'<p><b>Reported</b> · {_counts(case.get("actual"))}</p>')
    return (f'<li><span class="{"ok" if passed else "bad"}">{"Pass" if passed else "Fail"}</span>'
            f'<b>{_text(case["id"])} · {situation}</b><p>{_text(case["reason"])}</p>'
            f'{comparison}<small>{metrics}</small></li>')


def _scores(job):
    rows, details = [], []
    for candidate in job["candidates"]:
        name = _name(job, candidate["id"], short=True)
        selected = candidate["id"] == job["winner"]
        passed = sum(c["status"] == "pass" for c in candidate["cases"])
        count = len(candidate["cases"])
        verdict = "Selected" if selected else "Qualified" if candidate["qualified"] else "Rejected"
        rows.append(f'<tr class="{"chosen" if selected else ""}"><th scope="row">{name}</th>'
                    f'<td>{_text(candidate["score"])}</td><td>{passed}/{count}</td><td>{verdict}</td></tr>')
        samples = "".join(_case(case) for case in candidate["cases"])
        details.append(f'<details><summary>{name} · {passed} of {count} passed</summary>'
                       f'<ul>{samples}</ul></details>')
    if not rows:
        return "", ""
    table = ('<table><caption>Work samples</caption><thead><tr><th scope="col">Worker</th>'
             '<th scope="col">Score</th><th scope="col">Passed</th><th scope="col">Result</th>'
             f'</tr></thead><tbody>{"".join(rows)}</tbody></table>')
    return table, "".join(details)


def _job(job, number):
    diagnosis, method = job["diagnosis"], job.get("method") or {}
    winner = _name(job, job["winner"])
    table, samples = _scores(job)
    procedure = ""
    if method.get("instruction"):
        used = " · ".join(_text(s["title"]) for s in job["sources"] if s["id"] in method["source_ids"])
        origin = f'<p class="muted"><b>From</b> · {used}</p>' if used else ""
        label = "Combined method" if job.get("repositories") else "Method tested"
        procedure = (f'<h3>{label}</h3><p>{_text(method["instruction"])}</p>'
                     f'<p class="muted">{_text(method["reason"])}</p>{origin}')
        for trial in method.get("trials", []):
            procedure += (f'<details><summary>{_text(trial["id"])} alone</summary>'
                          f'<p>{_text(trial["instruction"])}</p></details>')
    findings = []
    for c in job["candidates"]:
        if c["id"] == "control" or c["qualified"]:
            continue
        for check in c["cases"]:
            if check["status"]=="pass":
                continue
            actual, expected = check.get("actual"), check.get("expected")
            errors = []
            if actual and expected:
                errors = [f"{key} {_text(actual.get(key))} instead of {_text(expected[key])}"
                          for key in _FIELDS if key in expected and actual.get(key)!=expected[key]]
            note = ", ".join(errors) or _text(check["reason"])
            findings.append(f'<b>{_name(job,c["id"],short=True)} · {_text(check["id"])}</b> · {note}')
    finding = f'<p class="finding">{"<br>".join(findings)}</p>' if findings else ""
    return (f'<article id="role-{number}"><div class="eyebrow">{_text(job["id"])} · {_text(job["title"])}</div>'
            f'<h2>{_text(job["role"])}</h2><div class="split"><section><h3>Skill needed</h3>'
            f'<strong>{_text(diagnosis["skill"])}</strong><p>{_text(diagnosis["reason"])}</p>'
            f'<h3>Access needed</h3><p>{_text(diagnosis["access"])}</p></section>'
            f'<section><h3>Decision</h3><strong>{winner}</strong><p>{_text(job["reason"])}</p>'
            f'{table}{finding}</section></div>{_repositories(job)}'
            f'<div class="split"><section>{procedure}{_evidence(job)}</section>'
            f'<section>{("<h3>Case evidence</h3>" + samples) if samples else ""}</section></div></article>')


def render(data: dict) -> str:
    """Return a standalone, script-free report with evidence for each selection."""
    jobs = data["jobs"]
    selected = sum(bool(j["winner"]) and j["winner"] != "control" for j in jobs)
    summary = f"{selected} of {len(jobs)} assignments filled" if jobs else "No assignments tested"
    if len(jobs)>1 and all(j["winner"]=="generalist" for j in jobs):
        summary = f"Generalists kept all {selected} assignments"
    if len(jobs) == 1:
        summary = "One worker selected" if selected else "No worker selected"
    nav = " ".join(f'<a href="#role-{n}">{_text(job["role"])}</a>'
                   for n, job in enumerate(jobs, 1))
    mode = {"Host": "Agent host", "API": "Model API", "Fixture": "Offline fixture"}.get(
        data["mode"], "Test run")
    return Template(_PAGE.read_text(encoding="utf-8")).substitute(
        mode=mode, run=_text(data["run"]), summary=summary,
        nav=f'<nav aria-label="Workers">{nav}</nav>' if len(jobs) > 1 else "",
        articles="".join(_job(job, n) for n, job in enumerate(jobs, 1)))
