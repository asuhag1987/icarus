"""Render an offline, script-free work report from a single growth run."""
from datetime import datetime
from html import escape
from pathlib import Path
from string import Template
from urllib.parse import urlsplit

_TEMPLATE = Path(__file__).with_name("org.html")


def _text(value):
    return "" if value is None else escape(str(value))


def _link(url):
    if isinstance(url, dict):
        url = url.get("url")
    if not isinstance(url, str) or any(c.isspace() or ord(c) < 32 or c in '\\<>"' for c in url):
        return ""
    try:
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https") or not parts.hostname or "@" in parts.netloc:
            return ""
        host = _text(parts.hostname)
    except ValueError:
        return ""
    return f'<a href="{_text(url)}" target="_blank" rel="noopener noreferrer">{host} ↗</a>'


def _facts(values):
    rows = "".join(f"<div><dt>{label}</dt><dd>{_text(prefix)}{_text(value)}</dd></div>"
                   for label, value, prefix in values if value is not None and value != "")
    return f'<dl class="facts">{rows}</dl>' if rows else ""


def _field(name, value, style=""):
    if value is None or value == "":
        return ""
    return f'<section class="{style}"><h3>{name}</h3><p>{_text(value)}</p></section>'


def _evaluation(worker, audition):
    winner = audition.get("winner")
    skills = worker.get("skills") or []
    info = _field("Responsibility", worker.get("objective"))
    info += _field("Assignment", worker.get("deliverable"))
    info += _field("Skill set", " · ".join(str(s) for s in skills))
    links = list(dict.fromkeys(filter(None, map(_link, worker.get("sources") or []))))
    if links:
        info += "<h3>Skill sources</h3>" + " · ".join(links)
    info += _field("Instructions", worker.get("instruction"))
    if audition:
        info += _field("Selection", winner or "No candidate selected")
        info += _field("Assessment", audition.get("reason"))
        for label, score in (audition.get("scores") or {}).items():
            if type(score) in (int, float) and 0 <= score <= 100:
                info += (f'<div class="score"><span>{_text(label)}</span>'
                         f'<meter min="0" max="100" value="{score}" aria-label="{_text(label)} out of 100">'
                         f'{score}</meter><span>{score:g}</span></div>')
    return f"<details><summary>Worker and audition</summary>{info}</details>" if info else ""


def _study(job):
    item = job.get("study")
    if not item:
        return ""
    verdicts = {r["id"]: r["verdict"] for r in item["verdicts"]}
    body = _field("Capability", item["topic"]) + _field("Method tested", item["instruction"])
    body += _field("Rationale", item["reason"])
    for row in item["sources"]:
        key=row["id"]
        tag="Used" if key in item["source_ids"] else "Reviewed"
        body += (f'<h3>{tag} · {_text(key)} · {_text(row["kind"])}</h3>'
                 f'<p><strong>{_text(row["title"])}</strong> · {_text(row["author"])}<br>'
                 f'{_link(row["url"])} · {_text(row["locator"])}</p>')
        body += _field("Evidence",row["provenance"])
        body += _field("Technique",row["technique"])
        body += _field("Limit",row["limitation"])
        body += _field("Test",row["test"])
        body += _field("Decision",verdicts.get(key))
    return f'<details><summary>What the worker learned</summary>{body}</details>'


def _outcome(result, simulated):
    if not result:
        return ""
    if result.get("kind") == "subscriptions":
        fields = (("arrivals", "Tagged arrivals", ""), ("starts", "Starts", ""),
                  ("paid", "First payments", ""), ("matured", "Completed windows", ""),
                  ("retained", "Retained subscribers", ""), ("refunds", "Refunds", ""),
                  ("cancellations", "Cancellations", ""), ("horizon_days", "Window in days", ""),
                  ("cost", "Cost", "$"), ("cost_per_retained", "Cost per retained subscriber", "$"))
    else:
        fields = (("exposures", "Exposures" if simulated else "Tagged arrivals", ""),
                  ("starts", "Starts", ""), ("returned", "Returns", ""), ("cost", "Cost", "$"))
    data = _facts([(name, result.get(key), prefix) for key, name, prefix in fields])
    label, tone = ("Simulated outcome", "sim") if simulated else ("Reported outcome", "")
    reason = _text(result.get("reason"))
    decision = _text(result.get("decision"))
    return (f'<section class="outcome {tone}"><h3>{label}</h3>{data}'
            f'<p><strong>{decision}</strong> {reason}</p></section>')


def _job(i, job, simulation, source_index):
    worker, audition, output, review = [job.get(k) or {} for k in ("worker", "audition", "output", "review")]
    title = _text(job.get("title") or f"Assignment {i}")
    role = _text(worker.get("title") or "Worker pending")
    status = job.get("status") or "Pending"
    held = status in ("Held", "Deferred") or review.get("verdict") == "revise"
    sim = simulation or status == "Simulated"
    tone = "hold" if held else "sim" if sim else ""
    tag = f'<span class="tag {tone}">{_text(status)}</span>'
    next_step = job.get("next") or "Next step pending."
    index = (f'<a class="joblink" href="#job-{i}"><span class="num">{i:02d}</span>'
             f'<span><b>{title}</b><small>{role}</small></span><span class="what">{_text(next_step)}</span>'
             f'{tag}<span class="arrow" aria-hidden="true">↓</span></a>')
    label = "Draft on hold" if held else "Work product"
    content = _field(label, output.get("asset"), "asset")
    if not content:
        content = '<p class="asset">No work product recorded.</p>'
    for key, caption in (("accepted", "Simulated acceptance"), ("blocked", "Simulated block")):
        if key in output:
            path = output[key]
            content += _field(caption, path["response"] + "\n" + path["next_action"])
    content += _outcome(job.get("result"), sim)
    steps = "".join(f"<li>{_text(step)}</li>" for step in output.get("steps") or [])
    if steps:
        content += f"<details><summary>Execution steps</summary><ol>{steps}</ol></details>"
    content += _evaluation(worker, audition) + _study(job)
    facts = _facts([("USD planned", job.get("cash"), "$"), ("Minutes", job.get("minutes"), "")])
    side = _field("Next action", next_step, "action") + _field("Access", job.get("access") or output.get("access"))
    side += _field("Measure", job.get("metric") or worker.get("metric"))
    side += _field("Verification", output.get("verify")) + _field("Stop rule", output.get("stop"))
    if review:
        side += _field("Review", " · ".join(filter(None, (review.get("verdict"), review.get("reason")))))
    side += _field("Hypothesis", job.get("hypothesis"))
    citations = [f'<a href="#source-{source_index[s]}">{_text(s)}</a>'
                 for s in job.get("source_ids") or [] if s in source_index]
    if citations:
        side += "<section><h3>Evidence</h3>" + " · ".join(citations) + "</section>"
    article = (f'<article id="job-{i}"><div class="row"><div class="row">{tag}'
               f'<span class="label">Job {i:02d}</span></div><a class="back" href="#work">All work ↑</a></div>'
               f'<h2>{title}</h2><strong>{role}</strong> <small> · {_text(job.get("id"))}</small>'
               f'<div class="grid"><div>{content}</div><aside>{side}{facts}</aside></div></article>')
    return index, article


def render(state):
    """Display relevant fields only. Never embed raw state, credentials or trial transcripts."""
    goal = state.get("goal") or "Growth team"
    created = str(state.get("created") or "")
    try:
        created = datetime.fromisoformat(created.replace("Z", "+00:00")).strftime("%d %b %Y")
    except ValueError:
        pass
    mode = state.get("mode") or "Unknown mode"
    simulation = mode == "Simulation"
    notice = ("Simulated run. Outcomes are fictional. No external actions." if simulation
              else "Private snapshot. This report cannot send, publish or authorize spending.")
    if state.get("phase") == "prelaunch":
        notice = "Prelaunch rehearsal. Responses are hypothetical. No placement or actual subscriber results."
    sources = [s for s in state.get("sources") or [] if isinstance(s, dict)]
    source_index = {s.get("id") or f"S{i}": i for i, s in enumerate(sources, 1)}
    jobs = [_job(n, job, simulation, source_index) for n, job in enumerate(state.get("jobs") or [], 1)]
    count = f"{len(jobs)} assignment" + ("" if len(jobs) == 1 else "s")
    budget = state.get("limits") or {}
    limits = _facts([("USD", budget.get("cash"), "$"), ("Minutes", budget.get("minutes"), "")])
    evidence = ""
    for n, s in enumerate(sources, 1):
        ref = _text(s.get("id") or f"S{n}")
        link = "" if simulation else _link(s.get("url"))
        evidence += (f'<li id="source-{n}"><strong>{ref}</strong> {link}'
                     f'<p>{_text(s.get("claim"))}</p></li>')
    summary = state.get("summary")
    intro = f"<p>{_text(summary)}</p>" if summary else ""
    if state.get("acquisition"):
        from .acquisition import verified
        if verified(state):
            review = state["acquisition"]
            intro = (_field("What a new person sees or hears",review["invitation"],"asset")
                     + _field("How they try it",review["trial"])
                     + _field("Independent review",review["reason"]) + intro)
        else:
            notice = "Acquisition evidence could not be verified. Hold this work."
    headline, _, brief = goal.partition(". ")
    if brief:
        goal = headline + "."
        intro += f"<details><summary>Operating brief</summary><p>{_text(brief)}</p></details>"
    for key, name in (("shared", "Shared material"), ("gaps", "Evidence limits")):
        if state.get(key):
            intro += f'<details><summary>{name}</summary><p>{_text(state[key])}</p></details>'
    return Template(_TEMPLATE.read_text(encoding="utf-8")).substitute(
        goal=_text(goal), length="long" if len(goal) > 135 else "",
        summary=intro, run=_text(state.get("id")),
        mode=_text(mode), created=_text(created), tone="sim" if simulation else "",
        notice=notice, limits=limits, count=count, index="".join(i for i, _ in jobs),
        jobs="".join(j for _, j in jobs),
        jump='<a href="#sources">View evidence ↓</a>' if evidence else "",
        sources=(f'<section id="sources" class="sources"><h2>Evidence</h2><ol>{evidence}</ol>'
                 '</section>') if evidence else "")
