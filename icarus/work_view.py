"""Offline output for one or more private specialist assignments."""
from html import escape

from .office_view import _HEAD, _money


_STYLE = """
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
"""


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
    head = _HEAD.replace("Growth team", "Specialist work").replace("</style>", _STYLE + "</style>")
    heading = "Offline rehearsal" if report.get("demo") else "Specialist work"
    parts = [head, '<header><b>Icarus · Growth team</b><span>Private · '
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
