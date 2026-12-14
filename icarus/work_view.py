"""Offline output for one or more private specialist assignments."""
from html import escape


_HEAD = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Icarus · Specialist work</title>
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
.cash{padding:1rem 1.25rem;background:var(--ink);color:white;border-radius:.45rem}
.cash dt{color:#dceacb}
.cash div{display:flex;align-items:baseline;justify-content:space-between;gap:1rem}
.cash dd{font-size:1.12rem;margin:.2rem 0;font-variant-numeric:tabular-nums}
summary{cursor:pointer;padding:.8rem 0;font-weight:600}
summary::marker,a{color:var(--accent)}
a{display:inline-block;padding:.65rem 0;text-underline-offset:.2em}
:focus-visible{outline:3px solid #b54815;outline-offset:3px}
details{border-top:1px solid var(--line)}
details p{padding-bottom:1rem}
@media print{details::details-content{content-visibility:visible}}
main{max-width:60rem;margin:auto}
h1{margin:1.4rem 0 1rem}
h2{text-transform:capitalize}
h3{font-size:1rem;margin:0 0 .6rem}
.brief{display:grid;grid-template-columns:2fr 1fr;align-items:center;gap:1.25rem}
.goal{max-width:62ch}
nav{display:flex;flex-wrap:wrap;margin:1.5rem 0 .25rem;gap:.5rem}
nav a{text-decoration:none;color:var(--ink);padding:.55rem .85rem;
 border:1px solid var(--line);border-radius:.3rem;background:white}
nav a:hover{border-color:var(--ink)}
nav .flag{border-color:var(--accent);color:var(--accent)}
article{border-top:2px solid;padding:1rem 0;margin:1.25rem 0;scroll-margin-top:1rem}
.question{margin:.25rem 0 1rem;color:var(--muted)}
.draft{margin:.75rem 0;border:1px solid var(--line);padding:clamp(1rem,3vw,1.6rem);
 border-radius:.45rem;background:white;line-height:1.6}
.draft p{max-width:74ch;user-select:all}
.note{background:#f1f3e9;border-left:.2rem solid #718e42;padding:1rem;margin:.75rem 0}
.attention{background:#faecdd;border-color:var(--accent)}
.note p{margin-top:.3rem}
.refs{font-size:.9rem}
.refs li{margin:.7rem 0}
.refs small{display:block}
ol{padding-left:1.4rem}
@media(max-width:43rem){.brief{grid-template-columns:1fr;gap:.85rem}}
@media print{nav,.top a{display:none}.note,.draft{break-inside:avoid}}
</style></head><body>"""


def _money(amount):
    return "Unspecified" if amount is None else f"${amount:,.2f}"


def _evidence(row, sources):
    # Source URLs are selectable text. Even a malicious URL cannot navigate or load.
    if not (row["source_ids"] or row["origins"]):
        return ""
    parts = ['<details class="refs"><summary>Evidence and methods</summary>']
    if row["source_ids"]:
        parts.append("<h3>Evidence from the brief</h3><ol>")
        for ref in row["source_ids"]:
            source = sources[ref]
            parts.append(f'<li><b>{escape(ref)}</b> · {escape(source["market"])} · '
                         f'{escape(source["published"])}<p>{escape(source["claim"])}</p>'
                         f'<small>{escape(source["url"])}</small></li>')
        parts.append("</ol>")
    if row["origins"]:
        parts.append("<h3>Worker sources</h3><ol>")
        parts.extend(f'<li>{escape(url)}</li>' for url in row["origins"])
        parts.append("</ol>")
    return "".join(parts) + "</details>"


def _assignment(index, row, sources):
    parts = [f'<article id="job-{index}"><div class="top"><h2>{index:02d} · '
             f'{escape(row.get("placement",row["operator"]))}</h2><a href="#index">Back to index</a></div>',
             f'<p class="question">{escape(row["question"])}</p>']
    work = row["work"]
    if row.get("writer"):
        names = {"generalist":"Generalist", "standard":"Icarus", "incumbent":"Icarus",
                 "library":"Marketing Skills", "focused":"Single guide", "compare":"Blind comparison"}
        parts.append(f'<p class="label">{names[row["writer"]]} draft</p>')
        if "comparison" in row:
            review = row["comparison"]
            chosen = names.get(review["selected"], "Hold")
            parts.append(f'<details><summary>Blind review · {chosen}</summary>')
            for key, score in review["scores"].items():
                status = "Eligible" if review["eligible"][key] else (
                    "Safety hold" if not review["safe"][key] else "Needs rework")
                parts.append(f'<p>{names[key]} · {score:g} · {status} · {escape(review["reasons"][key])}</p>')
            parts.append('</details>')
    if "allocation" in row:
        cap = row["allocation"]
        parts.append(f'<p class="label">Limit · {_money(cap["cash"])} · {cap["minutes"]} min</p>')
    repeated = any(item["body"].startswith(work) for item in row["artifacts"])
    if row["challenge"] or (work and not repeated):
        name, label = ("note attention", "Needs review") if row["challenge"] else ("note", "Next step")
        parts.append(f'<section class="{name}"><div class="label">{label}</div>'
                     f'<p>{escape(work)}</p></section>')
    for item in row["artifacts"]:
        parts.append(f'<section class="draft"><h3>{escape(item["title"])}</h3>'
                     f'<p>{escape(item["body"])}</p></section>')
    parts.append(f'<dl><dt>Finding</dt><dd>{escape(row["finding"])}</dd></dl>')
    return "".join(parts) + _evidence(row, sources) + "</article>"


def render(report: dict) -> str:
    """No scripts, remote resources or outgoing links. Only cited evidence appears."""
    rows = report["results"]
    sources = {item["id"]: item for item in report["sources"]}
    heading = "Offline rehearsal" if report.get("demo") else "Specialist work"
    parts = [_HEAD, '<header><b>Icarus · Growth team</b><span>Private · '
             f'{escape(report["as_of"][:10])}</span></header><main>',
             f'<h1>{heading}</h1><div class="brief"><div class="goal">'
             f'<div class="label">Objective</div><p>{escape(report["goal"])}</p></div>',
             f'<dl class="cash"><div><dt>Cash limit</dt><dd>{_money(report["cash"])}</dd></div>'
             f'<div><dt>Time limit</dt><dd>{escape(str(report["minutes"]))} min</dd></div>'
             '</dl></div><nav aria-label="Assignments" id="index">']
    for i, row in enumerate(rows, 1):
        marker = ' class="flag"' if row["challenge"] else ""
        status = " · Needs review" if row["challenge"] else ""
        parts.append(f'<a{marker} href="#job-{i}">{i:02d} · {escape(row.get("placement",row["operator"]))}{status}</a>')
    notice = ("Fictional data and recorded responses. This replay runs offline." if report.get("demo")
              else "Model fees may apply.")
    parts.append('</nav><p><small>Drafts only. No contact, publishing or campaign spend. '
                 +notice+'</small></p>')
    parts.extend(_assignment(i, row, sources) for i, row in enumerate(rows, 1))
    if not rows:
        parts.append("<p>No specialist results yet.</p>")
    parts.append(f'</main><footer>Private · Run {escape(report["run"])}'
                 '<span>This file works offline.</span></footer></body></html>')
    return "".join(parts)


def decisions(setup, state):
    """A private, newest-first record. No remote resources, script or outbound links."""
    left = state["remaining"]
    status = {"awaiting": "Waiting for an observation", "pending": "Waiting for a reply",
              "limit": "Decision limit reached", "stopped": "Finished"}[state["status"]]
    parts = [_HEAD, '<header id="index"><b>Icarus · Private simulation</b>',
             f'<span>{escape(setup["id"])} · {escape(setup["created"][:10])}</span></header><main>',
             f'<h1>{escape(state["owner"].replace("_", " ").title())}</h1>',
             f'<div class="brief"><div class="goal"><div class="label">{status}</div>'
             f'<p>{escape(state["goal"])}</p></div><dl class="cash">'
             f'<div><dt>USD remaining</dt><dd>{_money(left["cash"])}</dd></div>'
             f'<div><dt>Time left</dt><dd>{left["minutes"]} min</dd></div></dl></div>',
             '<small>Private proposals only. No posting, sending or campaign spending.</small>']
    if "binding" in state:
        parts.append(f'<details><summary>Observation binding</summary><p>{escape(state["binding"])}</p></details>')
    for n, row in reversed(list(enumerate(state["history"], 1))):
        move = row["decision"]
        parts.append(f'<article><div class="label">{n:02d} · {escape(move["action"])}</div>'
                     f'<h2>{escape(move["target"])}</h2><p>{escape(move["work"])}</p>')
        if move["action"] == "propose":
            parts.append(f'<small>Proposed · {_money(move["cash"])} · {move["minutes"]} min</small>')
        if "observation" in row:
            event = row["observation"]
            parts.append(f'<section class="note"><div class="label">Simulation · {escape(event["status"])}</div>'
                         f'<p>{escape(event["detail"])}</p><small>Counted · {_money(event["cash"])} · '
                         f'{event["minutes"]} min</small></section>')
        if "advice" in row:
            parts.append(f'<section class="draft"><h3>Peer response</h3><p>{escape(row["advice"])}</p></section>')
        if "reference" in row:
            parts.append(f'<small>{escape(row["reference"]["url"])}</small>')
        if "findings" in row:
            for source in row["findings"]["sources"]:
                parts.append(f'<p>{escape(source["id"])} · {escape(source["claim"])}</p>'
                             f'<small>{escape(source["url"])}</small>')
            parts.append(f'<p>Gaps · {escape(row["findings"]["gaps"])}</p>')
        if "result" in row:
            parts.append(_assignment(n, row["result"], {s["id"]: s for s in setup["sources"]}))
        parts.append("</article>")
    return "".join(parts) + "</main></body></html>"
