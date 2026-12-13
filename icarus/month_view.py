"""Standalone private report for the growth lead's monthly decision."""
from html import escape

from .commitments import totals as calculate_totals
from .decision_view import _HEAD, _evidence, _fields, _limits, _num, _usd
from .evidence import Stop


_STYLE = """
.lead h1{font-size:clamp(1.6rem,3.5vw,2.7rem)}
.budget{display:grid;grid-template-columns:repeat(2,1fr);gap:1rem;
 border-top:1px solid #ffffff50;margin-top:1.2rem;padding-top:1rem}
.budget span{display:flex;flex-direction:column;justify-content:space-between;
 font-size:.9rem;container-type:inline-size}
.budget b{font:normal 1.25rem Georgia,serif;font-size:clamp(1.125rem,15cqi,1.55rem);color:var(--gold)}
.hold{margin:1rem 0}
.note{margin:.7rem 0}
#sources+p{white-space:pre-line}
@media(min-width:54rem){.budget{grid-template-columns:repeat(5,1fr)}}
"""


def _budget(totals):
    unused = _usd(totals["held"]) if totals["held"] is not None else "No cap"
    amounts = (("Initial request", _usd(totals["initial"])),
               ("Conditional", _usd(totals["conditional"])),
               ("Maximum", _usd(totals["maximum"])),
               ("Unused at maximum", unused),
               ("Team time", _num(totals["hours"]) + " h"))
    return '<div class="budget">' + "".join(
        f"<span>{label}<b>{value}</b></span>" for label, value in amounts) + "</div>"


def _citations(keys, refs):
    return " · ".join(f'<a href="#source-{refs[key]}">{escape(key)}</a>'
                      for key in keys if key in refs)


def _checked(draft, limits, source_ids):
    """A saved report may be reopened after edits to its proposal or limits."""
    if not draft["totals"]:
        return draft
    try:
        if draft["totals"] == calculate_totals(draft["plan"], limits, source_ids):
            return draft
    except Stop:
        pass
    return dict(draft, totals={})


def _proposal(plan, refs):
    parts = [_fields(plan, alternatives="Other options"),
             '<h2 id="experiments">Proposed experiments</h2>']
    for test in plan["experiments"]:
        links = _citations(test["sources"], refs) or "No linked evidence"
        parts.append(f'<article><h3>{escape(test["name"])}</h3>'
                     f'<p><b>{_usd(test["first_usd"])}</b> initial · '
                     f'<b>{_usd(test["later_usd"])}</b> conditional · '
                     f'<b>{_num(test["hours"])} h</b> team time</p>')
        parts.append(_fields(test, audience="Audience", execution="What to do", timing="Timing",
                             why="Why this test", economics="Economics", release="When to release funds",
                             stop="When to stop"))
        parts.append(f'<p><b>Sources</b> {links}</p></article>')
    parts.append('<h2 id="resources">Resources needed</h2>')
    for ask in plan["resources"]:
        parts.append(f'<article><h3>{escape(ask["need"])}</h3>'
                     + _fields(ask, owner="Owner", when="Needed by", alternative="If unavailable")
                     + "</article>")
    if not plan["resources"]:
        parts.append("<p>No additional resources listed.</p>")
    parts.append("<h2>What happens next</h2>")
    parts.append(_fields(plan, risks="Risks", learning="What to learn", reinvestment="When to reinvest"))
    return "".join(parts)


def _reviews(history):
    parts = ['<h2 id="review">Review and revisions</h2>']
    for i, draft in reversed(list(enumerate(history, 1))):
        totals, review = draft["totals"], draft.get("review")
        if not totals:
            title = "Failed basic checks"
        elif not review:
            title = "Independent review pending"
        else:
            title = "Passed independent review" if review["approved"] else "Independent reviewer requested changes"
        parts.append(f"<article><h3>Draft {i} · {title}</h3>")
        if totals and i < len(history):
            parts.append(f'<p><b>Previous proposal</b> {escape(draft["plan"]["recommendation"])}</p>'
                         f'<p>{_usd(totals["initial"])} initial · {_usd(totals["maximum"])} maximum · '
                         f'{_num(totals["hours"])} h</p>')
        if review:
            parts.append(_fields(review, reason="Reason", objection="Strongest objection",
                                 change="What would change"))
        parts.append("</article>")
    return "".join(parts)


def _agenda(state, refs):
    parts = ['<h2 id="agenda">Decision record</h2>', f'<p><b>Founder’s goal</b> {escape(state["goal"])}</p>']
    for i, entry in enumerate(state["agenda"], 1):
        parts.append(f'<article><h3>{i} · {escape(entry["decision"].capitalize())}</h3>'
                     f'<p>{escape(entry["reason"])}</p>')
        if entry["questions"]:
            links = _citations(entry["added"], refs)
            parts.append("<ol>" + "".join(f"<li>{escape(q)}</li>" for q in entry["questions"]) + "</ol>")
            parts.append(f'<p><b>New sources</b> {links or "None recorded"}</p>')
        parts.append("</article>")
    return "".join(parts)


def render(state: dict) -> str:
    """Only the latest checked proposal can supply experiment and resource details."""
    status = state["status"]
    refs = {source["id"]: i for i, source in enumerate(state["sources"])}
    history = [_checked(entry, state["limits"], set(refs)) for entry in state["history"]]
    draft = history[-1] if history else None
    valid = bool(draft and draft["totals"] and status != "Held")
    if status == "Reviewed plan" and not valid:
        status = "Needs revision"
    reviewed = valid and status == "Reviewed plan" and draft.get("review", {}).get("approved")
    head = _HEAD.replace("Launch strategy", "Monthly growth plan").replace("</style>", _STYLE + "</style>")
    parts = [head, '<header><b class="brand">Icarus · Monthly growth plan</b><nav>']
    if valid:
        parts.append('<a href="#experiments">Experiments</a><a href="#resources">Resources</a>')
    if history:
        parts.append('<a href="#review">Review</a>')
    parts.append('<a href="#agenda">Decisions</a><a href="#sources">Evidence</a></nav></header>'
                 f'<main><div class="lead"><strong>Planning only · {escape(status)}</strong>')
    if valid:
        plan = draft["plan"]
        parts.append(f'<h1>{escape(plan["recommendation"])}</h1><p>{escape(plan["reasoning"])}</p>')
        parts.append(_budget(draft["totals"]))
    elif status == "Held":
        parts.append("<h1>Planning on hold</h1>")
        if state["agenda"]:
            parts.append(f'<p>{escape(state["agenda"][-1]["reason"])}</p>')
    elif draft:
        parts.append("<h1>Proposal failed checks</h1>")
    else:
        parts.append("<h1>Awaiting a proposal</h1>")
    parts.append('</div><p class="note">Estimates in USD. No results have been observed here. '
                 'No spending or outreach is authorized.</p>' + _limits(state["limits"]))
    if history and not reviewed:
        parts.append('<p class="hold"><b>Hold this draft.</b> It has yet to pass review.</p>')
        parts.append(_reviews(history))
    if valid:
        parts.append(_proposal(plan, refs))
    if reviewed:
        parts.append(_reviews(history))
    parts.extend((_agenda(state, refs), _evidence(state["sources"], state["gaps"]),
                  '</main><footer>Private planning report<a href="#top">Back to top ↑</a></footer></body></html>'))
    return "".join(parts)
