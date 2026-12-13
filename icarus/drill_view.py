"""Private, offline execution report. Render only the supplied rehearsal evidence."""
from html import escape
from pathlib import Path
from string import Template

_PAGE = Path(__file__).with_name("drill.html")
_ACTIONS = {"reserve": "Reserved", "reassign": "Reassigned", "hold": "Frozen",
            "settle": "Settled"}


def _text(value):
    return escape(str(value)) if value is not None else ""


def _money(value):
    if value is None:
        return "—"
    if type(value) is float and value == round(value, 2):
        value = f"{value:.2f}"
    return "$" + _text(value)


def _capacity(amounts):
    return f'{_money(amounts["cash"])} · {_text(amounts["minutes"])} min'


def _balance(data):
    rows = []
    for key, label in (("limits", "Limit"), ("spent", "Used"), ("reserved", "Reserved"),
                       ("remaining", "Available")):
        amounts = data[key]
        rows.append(f'<tr><th scope="row">{label}</th><td>{_money(amounts["cash"])}</td>'
                    f'<td>{_text(amounts["minutes"])} min</td></tr>')
    return "".join(rows)


def _event(event):
    action = event["action"]
    word = _text(_ACTIONS.get(action, action))
    if event.get("status"):
        word += " · " + _text(event["status"])
    meta = []
    if event.get("actual"):
        meta.append("Reported " + _capacity(event["actual"]))
    if event.get("receipt"):
        meta.append("Receipt " + _text(event["receipt"]))
    note = f'<small>{" · ".join(meta)}</small>' if meta else ""
    tint = ' class="transfer"' if action == "reassign" else ""
    return (f'<li{tint}><div><strong>{_text(event["job"])} · {word}</strong>'
            f'<p>{_text(event["reason"])}</p>{note}</div>'
            f'<div class="change"><small>Available before → after</small>'
            f'{_capacity(event["before"])} → {_capacity(event["after"])}</div></li>')


def _outcome(job):
    counts = job.get("counts")
    if not counts:
        return ""
    fields = [("Arrivals", "arrivals"), ("Starts", "starts"), ("Paid", "paid"),
              ("Full window", "matured"), ("Retained", "retained"),
              ("Refunds", "refunds"), ("Cancellations", "cancellations")]
    facts = "".join(f'<div><dt>{label}</dt><dd>{_text(counts[key])}</dd></div>'
                    for label, key in fields if counts.get(key) is not None)
    if job.get("cost_per_retained") is not None:
        facts += f'<div><dt>Cost per retained</dt><dd>{_money(job["cost_per_retained"])}</dd></div>'
    days = _text(counts.get("horizon_days"))
    window = (f'<small>Retained counts renewals without a cancellation or refund '
              f'over a completed {days}-day window.</small>' if days else "")
    return f'<dl>{facts}</dl>{window}'


def _job(job):
    status = job["status"]
    tone = {"accepted": "ok", "unknown": "warn", "blocked": "warn"}.get(status, "")
    worker = _text(job.get("worker") or "No worker selected")
    method = " · " + _text(job["method"]) if job.get("method") else ""
    skills = " · ".join(map(_text, job.get("skills") or []))
    scores = " · ".join(f"{_text(k)} {_text(v)}" for k, v in (job.get("scores") or {}).items())
    detail = ""
    if scores:
        detail += f"<p><b>Blind scores</b> &nbsp;{scores}</p>"
    if skills:
        detail += f"<p><b>Methods</b> &nbsp;{skills}</p>"
    if job.get("lesson"):
        detail += f'<p><b>Next trial</b> {_text(job["lesson"])}</p>'
    if job.get("asset"):
        detail += f'<p class="asset">{_text(job["asset"])}</p>'
    if detail:
        detail = f"<details><summary>Worker and work sample</summary>{detail}</details>"
    access = (f'<p class="access"><b>Access needed</b> &nbsp;{_text(job["access"])}</p>'
              if job.get("access") else "")
    return (f'<article><div class="identity"><div class="line"><b>{_text(job["id"])}</b>'
            f'<span class="status {tone}">{_text(status)}</span></div>'
            f'<h3>{_text(job["title"])}</h3><small>{worker}{method}</small></div>'
            f'<div><strong>{_text(job.get("decision"))}</strong><p>{_text(job.get("next"))}</p>'
            f'{_outcome(job)}{access}{detail}</div></article>')


def render(data: dict) -> str:
    """Summarize reallocations from the event log without inferring live results."""
    events, jobs = data["events"], data["jobs"]
    moves = [_text(e["job"]) for e in events if e["action"] == "reassign"]
    title = "Capacity moved to " + ", ".join(moves) if moves else "No capacity reassigned"
    waiting = ", ".join(map(_text, data.get("waiting") or []))
    checks = data.get("checks") or []
    return Template(_PAGE.read_text(encoding="utf-8")).substitute(
        run=_text(data["id"]), headline=title, summary=_text(data["summary"]),
        balance=_balance(data), waiting=f"<p>Waiting for capacity · {waiting}</p>" if waiting else "",
        jobs="".join(map(_job, jobs)), events="".join(map(_event, events)),
        checks="".join(f"<li>{_text(check)}</li>" for check in checks),
        count=f"{len(checks)} passed" if checks else "No checks recorded")
