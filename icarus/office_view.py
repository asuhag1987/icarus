"""Standalone, read-only founder view of the current growth operation."""
from html import escape
import json
from urllib.parse import quote


_HEAD = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Icarus · Growth team</title>
<style>
:root{--ink:#132f30;--paper:#fbfaf5;--line:#c9d1c8;--muted:#4b635f;--accent:#923e1c}
*{box-sizing:border-box;min-width:0}
body{margin:auto;max-width:70rem;padding:0 clamp(1rem,4vw,3rem) 3rem;background:var(--paper);
 color:var(--ink);font:1rem/1.5 system-ui,sans-serif;overflow-wrap:anywhere}
header,footer,.top{display:flex;align-items:center;justify-content:space-between;gap:.5rem;flex-wrap:wrap}
header,footer{padding:1rem 0}header{border-bottom:2px solid}
header b{font-size:1.15rem}
h1,h2{font:normal 1.75rem/1.1 Georgia,serif;letter-spacing:-.02em;margin:.5rem 0}
h1{font-size:clamp(1.9rem,4.5vw,3.3rem);max-width:27ch}
p,dl,dd{margin:0;white-space:pre-wrap}
dt,.label{font-size:.77rem;letter-spacing:.08em;text-transform:uppercase;font-weight:700;color:var(--accent)}
dd{margin:.2rem 0 1rem}
header span,footer,small{color:var(--muted);font-size:.91rem}
.intro{display:grid;grid-template-columns:1.6fr 1fr;gap:2rem;margin:1.5rem 0;align-items:center}
.choice{font-size:1.1rem;max-width:63ch}
.cash{padding:1rem 1.25rem;background:var(--ink);color:white;border-radius:.45rem}
.cash dt{color:#dceacb}
.cash div{display:flex;align-items:baseline;justify-content:space-between;gap:1rem}
.cash dd{font-size:1.12rem;margin:.2rem 0;font-variant-numeric:tabular-nums}
.ask{border:1px solid var(--line);background:#fff;padding:clamp(1rem,3vw,2rem);border-radius:.45rem}
.price{font-size:1.1rem}
.scope{margin-top:1.5rem;display:grid;grid-template-columns:1fr 1fr;gap:0 2rem}
.asset{background:#f3f4e9;border-left:.22rem solid #718e42;padding:1rem;margin:.5rem 0}
summary{cursor:pointer;padding:.8rem 0;font-weight:600}
summary::marker,a{color:var(--accent)}
a{display:inline-block;padding:.65rem 0;text-underline-offset:.2em}
:focus-visible{outline:3px solid #b54815;outline-offset:3px}
details{border-top:1px solid var(--line)}
details p{padding-bottom:1rem}
.log{margin:2rem 0 0;border-bottom:1px solid var(--line)}
.log summary small{font-weight:400;display:block;margin-top:.2rem}
@media(max-width:43rem){.intro,.scope{grid-template-columns:1fr}.intro{gap:1rem}.cash{padding:.7rem 1rem}}
@media print{details::details-content{content-visibility:visible}.download{display:none}}
</style></head><body>"""


def _money(amount):
    return "Unspecified" if amount is None else f"${amount:,.2f}"


def _facts(row, fields):
    return "".join(f"<div><dt>{label}</dt><dd>{escape(row[key])}</dd></div>"
                   for key, label in fields if row[key])


def _request(item):
    decision = item["kind"] == "decision"
    heading = "Founder decision" if decision else "Awaiting independent evidence"
    amount = "Requested" if decision else "Approved limit"
    parts = [f'<section class="ask"><div class="top"><span class="label">{heading}</span>'
             f'<b class="price">{amount} &nbsp; {_money(item["amount"])}</b></div>',
             f'<h1>{escape(item["title"])}</h1><p>{escape(item["reason"])}</p>',
             '<dl class="scope">', _facts(item, (
                 ("experiment", "Experiment"), ("route", "How we reach people"),
                 ("access", "Required access"), ("alternative", "If unavailable"),
                 ("path", "Path to first use"), ("signal", "What to watch"))), '</dl>']
    if item["asset"]:
        parts.append(f'<details><summary>Review the exact work</summary>'
                     f'<p class="asset">{escape(item["asset"])}</p></details>')
    if decision:
        sample = {"binding": item["binding"], "output": {"verdict": "decline", "detail": "..."}}
        url = "data:application/json;charset=utf-8," + quote(json.dumps(sample, indent=2), safe="")
        parts.append(f'<details class="download"><summary>Response template</summary>'
                     f'<a download="decline-sample.json" href="{url}">Download sample decline (JSON)</a>'
                     '<p>Downloading does nothing to this request. Replace the dots with a reason '
                     'before returning a decision to the operator.</p></details>')
    else:
        parts.append('<p>Record what actually happened and the cost. Approval alone cannot confirm delivery.</p>')
    return "".join(parts) + "</section>"


def render(summary: dict) -> str:
    """Display recorded facts only. The downloadable example never submits a decision."""
    rehearsal = summary["mode"] == "prelaunch"
    mode = "Prelaunch rehearsal · No external actions" if rehearsal else "Live operations"
    budget = summary["budget"]
    parts = [_HEAD, f'<header><b>Icarus · Growth team</b><span>{mode}</span></header>',
             '<main><div class="intro"><div><div class="label">Team recommendation</div>',
             f'<p class="choice">{escape(summary["recommendation"])}</p></div>',
             '<dl class="cash">']
    for key, label in (("ceiling", "Ceiling"), ("spent", "Spent"), ("held", "Held")):
        parts.append(f'<div><dt>{label}</dt><dd>{_money(budget[key])}</dd></div>')
    parts.append('</dl></div>')
    if rehearsal:
        parts.append('<p><small>All amounts and decisions are simulated.</small></p>')
    parts.append(f'<p><b>{escape(summary["stage"])}</b></p>')
    if summary["request"]:
        parts.append(_request(summary["request"]))
    else:
        parts.append('<h1>No founder request pending</h1>')
    parts.append(f'<section class="log"><h2>Team activity</h2>'
                 f'<details><summary>Original objective</summary><p>{escape(summary["goal"])}</p></details>')
    for entry in reversed(summary["history"]):
        parts.append(f'<details><summary>{escape(entry["title"])}'
                     f'<small>{escape(entry["role"])} · {escape(entry["action"])}</small></summary>'
                     '<dl>' + _facts(entry, (("reason", "Why"), ("work", "Work"), ("result", "Result")))
                     + '</dl>')
        for item in entry.get("artifacts",[]):
            parts.append(f'<h3>{escape(item["title"])}</h3><p class="asset">{escape(item["body"])}</p>')
        parts.append('</details>')
    if not summary["history"]:
        parts.append("<p>No activity recorded yet.</p>")
    parts.append(f'</section></main><footer>Private · Run {escape(summary["run"])}'
                 '<span>This page sends nothing.</span></footer></body></html>')
    return "".join(parts)
