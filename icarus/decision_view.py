"""Standalone founder report for a proposed launch decision."""
from html import escape

from .evidence import Stop, valid_url


_HEAD = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<meta name="referrer" content="no-referrer">
<title>Icarus · Launch strategy</title><style>
:root{--ink:#113f35;--quiet:#456157;--line:#cedbd1;--gold:#ffcf85}
*{box-sizing:border-box;min-width:0}
body{margin:auto;padding:0 clamp(1rem,4vw,3rem);max-width:73rem;background:#faf9f4;color:#233f36;
 font:1rem/1.5 Arial,sans-serif;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}
h1,h2,h3,p,dl,dd,ol{margin:0}
h1,h2,h3,.brand{font:normal 1.45rem/1.15 Georgia,serif;color:var(--ink);letter-spacing:-.025em}
h1{font-size:clamp(2rem,5vw,3.7rem);margin:.4rem 0 .8rem;color:white}
h2{font-size:clamp(1.6rem,3vw,2.15rem);padding:2rem 0 .6rem;border-bottom:2px solid;margin-bottom:.85rem}
h3{margin-bottom:.5rem}
header,nav,footer{display:flex;align-items:center;flex-wrap:wrap;gap:.5rem 1rem}
header,footer{justify-content:space-between;padding:1.2rem 0}
a{color:var(--ink);text-underline-offset:.2em}
:focus-visible{outline:3px solid #ae551d;outline-offset:3px}
small,nav,footer,dt,.note{font-size:.91rem;color:var(--quiet)}
small{display:block}
.lead{background:var(--ink);color:#fffaf0;padding:clamp(1.2rem,4vw,2.4rem);border-radius:.8rem}
.lead strong{color:var(--gold)}
.lead p{max-width:76ch}
.hold{padding:.85rem 1rem;background:#ffe9ca;color:#75360f}
p+p,ol,dl,table{margin-top:.75rem}
ol{padding-left:1.35rem}
li+li{margin-top:.4rem}
dl{display:grid;grid-template-columns:10rem auto;gap:.5rem 1rem}
dt{font-weight:bold}
dd{white-space:pre-line}
article{padding:1rem 0;border-bottom:1px solid var(--line)}
table{width:100%;border-collapse:collapse;font-size:.94rem;text-align:right}
td,th{padding:.75rem .45rem;border-bottom:1px solid var(--line)}
th:first-child{text-align:left;width:26%}
thead{color:var(--quiet);font-size:.83rem}
.pick{background:#e1eee5}
:target{scroll-margin-top:1rem}
@media(max-width:53rem){
 dl{display:block}dt{margin-top:.65rem}
 table,tbody{display:block}
 thead{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
 tr{display:grid;grid-template-columns:repeat(2,1fr);text-align:left}
 th:first-child{grid-column:1/-1;width:auto}
 td:before{display:block;content:attr(data-label);font-size:.82rem;color:var(--quiet)}
}
@media print{
 nav,footer{display:none}body{background:white;padding:0;font-size:10pt}
 .lead,.lead *{background:white;color:var(--ink)!important}
 article,tr{break-inside:avoid}h2,h3{break-after:avoid}
}
</style></head><body id="top">"""


def _num(n):
    if isinstance(n, int):
        return f"{n:,}"
    if 0 < n < .01:
        return "&lt;0.01"
    return f"{n:,.2f}".rstrip("0").rstrip(".")


def _usd(n):
    return "—" if n is None else "$" + _num(n)


def _fields(data, **labels):
    return "<dl>" + "".join(f"<dt>{title}</dt><dd>{escape(data[key])}</dd>"
                            for key, title in labels.items()) + "</dl>"


def _limits(limits):
    cash, hours = limits["cash"], limits["hours"]
    money = _usd(cash) if cash is not None else "No cap supplied"
    time = _num(hours) + " h" if hours is not None else "No cap supplied"
    return f"<p><b>Cash limit</b> {money} · <b>Team time limit</b> {time}</p>"


def _review(history):
    pieces = []
    for i, draft in reversed(list(enumerate(history, 1))):
        item = draft.get("review")
        if not draft["rows"]:
            title = "Failed basic checks"
        elif not item:
            title = "Independent review pending"
        else:
            verdict = "passed" if item["approved"] else "requested changes"
            title = f'Independent review {verdict} · {escape(draft["plan"]["pick"])}'
        body = (_fields(item, reason="Reason", objection="Strongest objection", change="What would change")
                if item else "<p>An independent reviewer still needs to check the assumptions.</p>")
        pieces.append(f'<article><h3>Draft {i} · {title}</h3>{body}</article>')
    return '<h2 id="review">Review history</h2>' + "".join(pieces)


def _comparison(plan, rows):
    labels = ("Starts · low / base / high", "First start", "Budget", "Team time", "Budget / start", "Starts / team h")
    table = ["<table><thead><tr><th scope=\"col\">Route</th>",
             *(f'<th scope="col">{label}</th>' for label in labels), "</tr></thead><tbody>"]
    for i, (route, row) in enumerate(zip(plan["routes"], rows)):
        fit = {True: "Within limits", False: "Over limit", None: "Limits unknown"}[row["feasible"]]
        chosen = route["name"] == plan["pick"]
        starts = " / ".join(_num(route[k]) for k in ("low", "base", "high"))
        first = _num(route["first_hours"]) + " h" if route["base"] else "Unlikely"
        values = (starts, first, _usd(route["cash"]), _num(route["hours"]) + " h",
                  _usd(row["cost_per_start"]), _num(row["starts_per_hour"]))
        table.append('<tr class="pick">' if chosen else "<tr>")
        table.append(f'<th scope="row"><a href="#route-{i}">{escape(route["name"])}</a>'
                     f'<small>{fit} · {escape(route["confidence"])} confidence</small></th>')
        table.extend(f'<td data-label="{label}">{value}</td>' for label, value in zip(labels, values))
        table.append("</tr>")
    return ('<h2 id="compare">Route comparison</h2>'
            f'<p><b>Earliest likely start under known limits</b> {escape(plan["fastest"])} · '
            f'<b>Lead’s efficiency pick across cash and hours</b> {escape(plan["efficient"])}</p>'
            '<p class="note">A start means one new person taking their first product action within '
            'seven days of approval. Time to first start includes preparation and waiting. Rates use the base '
            'estimate and the full proposed test budget in USD. Actual spend can be lower. A dash means the rate is undefined.</p>'
            + "".join(table) + "</tbody></table>")


def _assumptions(plan, rows, refs):
    out = ['<h2 id="assumptions">How the estimates were made</h2>']
    for i, (route, row) in enumerate(zip(plan["routes"], rows)):
        citations = " · ".join(f'<a href="#source-{refs[key]}">{escape(key)}</a>'
                               for key in route["evidence"] if key in refs)
        out.append(f'<article id="route-{i}"><h3>{escape(route["name"])}</h3>'
                   f'<p>{escape(route["mechanism"])}</p>')
        out.append(_fields(route, basis="Assumptions", uncertainty="Uncertainty", repeat="Repeatability"))
        if row["dominated_by"]:
            better = ", ".join(map(escape, row["dominated_by"]))
            out.append(f"<p><b>Stronger on first-week numbers and confidence, before repeatability</b> · {better}</p>")
        if route["name"] != plan["pick"] and row.get("starts_to_match") is not None:
            cost = row.get("cash_starts_to_match")
            cash = f' and {_num(cost)} total starts to match its return per dollar' if cost is not None else ""
            out.append(f'<p>At the proposed effort and spend, this option needs at least '
                       f'{_num(row["starts_to_match"])} total starts to match the preferred route’s '
                       f'base rate per team hour{cash}.</p>')
        out.append(f'<p><b>Sources</b> {citations or "No linked evidence"}</p></article>')
    return "".join(out)


def _action(plan):
    parts = ['<h2 id="resources">Resources needed</h2>']
    for resource in plan["resources"]:
        parts.append(f'<article><h3>{escape(resource["item"])} · {escape(resource["amount"])}</h3>'
                     + _fields(resource, purpose="For", needed_by="Needed by", if_missing="If missing")
                     + "</article>")
    if not plan["resources"]:
        parts.append("<p>No additional resources listed.</p>")
    parts.append('<h2 id="test">Proposed test</h2><ol>')
    parts.extend(f"<li>{escape(step)}</li>" for step in plan["steps"])
    parts.append("</ol>")
    parts.append(_fields(plan, encounter="What people see", path="Path to first use", measure="How to measure",
                         scale="When to scale", stop="When to stop", switch="When to switch", fallback="Fallback"))
    return "".join(parts)


def _evidence(sources, gaps):
    parts = ['<h2 id="sources">Evidence and gaps</h2>']
    if gaps:
        parts.append(f"<p><b>Open questions</b> {escape(gaps)}</p>")
    if not sources:
        parts.append("<p>No external evidence supplied.</p>")
    for i, source in enumerate(sources):
        url = source["url"]
        link = escape(url)
        try:
            if valid_url(url).lower().startswith("https://"):
                link = f'<a href="{link}" rel="noreferrer noopener">{link}</a>'
        except (Stop, ValueError):
            link = "Invalid source URL"
        parts.append(f'<article id="source-{i}"><b>{escape(source["id"])}</b> · '
                     f'{escape(source["market"])} · {escape(source["published"])}'
                     f'<p>{escape(source["claim"])}</p><small>{link}</small></article>')
    return "".join(parts)


def render(state: dict) -> str:
    """Show only the latest proposal, with every review kept for context."""
    history, sources = state["history"], state["sources"]
    draft = history[-1] if history else None
    valid = bool(draft and draft["rows"])
    nav = ('<a href="#compare">Compare</a><a href="#resources">Resources</a>'
           '<a href="#test">Test</a><a href="#review">Review</a>' if valid else "")
    parts = [_HEAD, f'<header><b class="brand">Icarus · Launch strategy</b><nav>{nav}'
             '<a href="#sources">Evidence</a></nav></header><main>',
             f'<div class="lead"><strong>Planning only · {escape(state["status"])}</strong>']
    if valid:
        plan, rows = draft["plan"], draft["rows"]
        picked = next(r for r in plan["routes"] if r["name"] == plan["pick"])
        parts.append(f'<h1>{escape(plan["pick"])}</h1><p>{escape(plan["why"])}</p>'
                     f'<p><strong>7-day base estimate · {_num(picked["base"])} starts</strong>'
                     f' · {_usd(picked["cash"])} budget · {_num(picked["hours"])} team hours</p>')
    elif draft:
        parts.append("<h1>Comparison failed</h1><p>Hold this draft until the plan passes basic checks.</p>")
    elif state["status"] == "Insufficient evidence":
        parts.append("<h1>More evidence needed</h1><p>Supply at least two distinct sources to compare routes.</p>")
    else:
        parts.append("<h1>Awaiting a proposal</h1><p>No valid plan is available for review yet.</p>")
    parts.append('</div><p class="note">These are planning assumptions. No results have been observed '
                 'here and no spending or outreach is authorized.</p>')
    parts.append(f'<p><b>Goal</b> {escape(state["goal"])}</p>' + _limits(state["limits"]))
    if valid:
        review = draft.get("review")
        ready = state["status"] == "Reviewed plan" and review and review["approved"]
        if not ready:
            warning = ("Independent review is pending." if not review
                       else "The independent reviewer requested changes." if not review["approved"]
                       else "The decision is still open.")
            parts.append(f'<p class="hold"><b>Hold this draft.</b> {warning}</p>' + _review(history))
        refs = {s["id"]: i for i, s in enumerate(sources)}
        parts.extend((_comparison(plan, rows), _action(plan), _assumptions(plan, rows, refs)))
        if ready:
            parts.append(_review(history))
    elif history:
        parts.append(_review(history))
    parts.extend((_evidence(sources, state["gaps"]), '</main><footer>Private planning report'
                  '<a href="#top">Back to top ↑</a></footer></body></html>'))
    return "".join(parts)
