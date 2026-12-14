"""Private, self-contained decision journal. Only render the rehearsal record."""
from html import escape
from urllib.parse import urlsplit

from .evidence import Stop, valid_url


_HEAD = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Icarus · Growth team</title>
<style>
*{box-sizing:border-box;min-width:0}
body{margin:auto;padding:0 clamp(1rem,5vw,4rem) 3rem;max-width:72rem;overflow-wrap:anywhere;
 background:#f8f8f2;color:#193d36;font:1rem/1.55 system-ui,sans-serif}
header,footer,nav{display:flex;align-items:center;justify-content:space-between;gap:.6rem;flex-wrap:wrap}
header,footer{padding:1.25rem 0}
nav{justify-content:start;gap:1rem;font-size:.92rem}
a,summary{color:#12644f;cursor:pointer;text-underline-offset:.2em}
:focus-visible{outline:3px solid #c36823;outline-offset:3px}
h1,h2,p{margin:0}
h1,h2{font:normal clamp(1.65rem,3.2vw,2.4rem)/1.16 Georgia,serif;letter-spacing:-.035em}
h2{margin:.32em 0}
h3,small,footer{font:bold .76rem/1.5 system-ui,sans-serif;letter-spacing:.06em;color:#49655c}
h3,small{text-transform:uppercase}
h3{margin:1.1rem 0 .25rem}
p{white-space:pre-wrap}
.tag{font-size:.85rem;font-weight:600;padding:.35em .75em;border-radius:.35rem;background:#f8e6c6;color:#723910}
.hero,.work{display:grid;grid-template-columns:1.8fr 1fr;gap:2rem;background:#163e36;
 color:#fffef4;padding:clamp(1.1rem,3.8vw,2.4rem);border-radius:.85rem}
.hero small,.hero h3{color:#fcce89}
.hero aside{border-left:1px solid #55766e;padding-left:1.7rem}
.hero aside p{font-size:1.35rem;font-variant-numeric:tabular-nums}
.hero a{color:inherit}
.work{background:white;color:inherit;border:1px solid #d5ded6;margin-top:1.4rem}
.work h2{font-size:1.65rem}
.asset{font:1.24rem/1.55 Georgia,serif;border-left:3px solid #d48645;padding-left:1rem;margin-top:.8rem}
section,nav{margin:1.45rem 0}
summary{padding:.8rem 0;font-weight:600}
details,article,footer{border-top:1px solid #cad8d0}
details[open]{padding-bottom:1rem}
article{padding:1.1rem 0}
article b{display:block;font-size:1.1rem;margin:.18rem 0}
article details{border:0;font-size:.94rem}
article summary{padding:.5rem 0 0}
.note{margin-top:.6rem;color:#7e411f}
:target{scroll-margin-top:1rem;outline:2px solid #ce853c;outline-offset:.35rem}
@media(max-width:44rem){
 .hero,.work{display:block}.hero aside{border:0;border-top:1px solid #55766e;margin-top:1rem;padding:1rem 0 0}
 .hero aside p{font-size:1.1rem}header{padding:1rem 0}nav{gap:.75rem}
}
@media print{body{padding:0;background:white;font-size:10pt}.hero,.hero small,.hero h3{background:white;color:inherit}
 nav{display:none}details::details-content{display:block;content-visibility:visible}}
</style></head>"""


def _text(value):
    if isinstance(value, bool):
        return "Yes" if value else "No"
    return "" if value is None else escape(str(value))


def _fields(data, labels):
    return "".join(f'<h3>{label}</h3><p>{_text(data[key])}</p>'
                   for key, label in labels if data.get(key) not in (None, ""))


def _resources(data):
    parts = []
    if data.get("minutes") is not None:
        parts.append(_text(data["minutes"]) + " min")
    if data.get("cash") is not None:
        cash = data["cash"]
        parts.append("$" + (f"{cash:.2f}" if isinstance(cash, float) else _text(cash)))
    return " · ".join(parts)


def _source(index, source, *, study=False):
    link = ""
    try:
        url = valid_url(source.get("url"))
        if not any(ord(c) < 32 or c == '"' for c in url) and "@" not in urlsplit(url).netloc:
            link = f'<a rel="noreferrer noopener" target="_blank" href="{_text(url)}">{_text(url)}</a>'
    except (Stop, ValueError):
        pass
    fields = [("market", "Market"), ("published", "Published")]
    if study:
        fields = [("author", "Author"), ("locator", "Location"), ("provenance", "Basis"),
                  ("technique", "Technique"), ("limitation", "Limitation"), ("test", "Test"),
                  ("verdict", "Assessment"), ("selected", "Used in method")]
    info = _fields(source, fields)
    title = source.get("title" if study else "claim")
    return (f'<details id="source-{index}"><summary>{_text(source.get("id"))} · '
            f'{_text(title)}</summary>{link}{info}</details>')


def _citations(ids, refs, title="Evidence"):
    links = [f'<a href="#source-{refs[key]}">{_text(key)}</a>' if key in refs
             else _text(key) + " (missing)" for key in ids or [] if isinstance(key, str)]
    return f"<h3>{title}</h3>" + " · ".join(links) if links else ""


_ROUTE = [("audience", "Audience"), ("route", "How to reach them"), ("access", "Access needed"),
          ("path", "How to try it"), ("signal", "What to watch")]


def _label(entry):
    action = (entry.get("move") or {}).get("action")
    verdict = (entry.get("review") or {}).get("approved")
    if action == "attempt":
        if verdict is True:
            return "Approved for rehearsal"
        if verdict is False:
            return "Rejected draft"
        return "Unreviewed draft"
    title = {"consult": "Consultation", "research": "Research", "stop": "Stop"}.get(action, "Decision")
    if verdict is False:
        return title + " rejected"
    return "Stop approved" if action == "stop" and verdict is True else title


def _outcome(entry):
    observation = entry.get("observation") or {}
    if not observation:
        return ""
    parts = ["Simulated outcome", _text(observation.get("status")), _resources(observation)]
    if observation.get("status") == "unknown":
        parts.extend(["Full limit held", _resources(entry.get("move") or {})])
    return (f'<p class="note"><strong>{" · ".join(filter(None, parts))}</strong><br>'
            f'{_text(observation.get("detail"))}</p>')


def _step(index, entry, refs, featured):
    move, review, expert = (entry.get(key) or {} for key in ("move", "review", "expert"))
    body = _citations(move.get("evidence"), refs)
    if _resources(move) and move.get("action") != "stop":
        body += f'<h3>Resource limit</h3>{_resources(move)}'
    if featured:
        body += '<p><a href="#work">See invitation and route ↑</a></p>'
    else:
        body += _fields(move, [("asset", "Draft"), *_ROUTE])
    if move.get("action") == "consult":
        body += _fields(move.get("assignment") or {}, [
            ("role", "Requested expertise"), ("question", "Question"), ("topic", "Topic"),
            ("learn", "Study requested"), ("deliverable", "Requested work")])
    if move.get("action") == "research":
        body += _fields(move.get("assignment") or {}, [("topic", "Topic")])
    body += _fields(expert, [("work", "Work"), ("instruction", "Method"), ("reason", "Method choice")])
    body += _citations(expert.get("source_ids") or expert.get("evidence"), refs, "Contributor evidence")
    studies = [_source(f"{index}-{n}", s, study=True) for n, s in enumerate(expert.get("evidence") or [], 1)
               if isinstance(s, dict)]
    if studies:
        body += "<h3>Method sources</h3>" + "".join(studies)
    more = f'<details><summary>Work and evidence</summary>{body}</details>' if body else ""
    finding = "Challenge" if expert.get("challenge") else "Finding"
    if expert.get("role"):
        finding += " · " + _text(expert["role"])
    added = _citations(entry.get("added"), refs, "New evidence")
    return (f'<article id="step-{index}"><small>{index:02d} &nbsp; {_label(entry)}</small>'
            f'<b>{_text(move.get("title"))}</b><p>{_text(move.get("reason"))}</p>'
            f'{_fields(review, [("reason", "Review")])}{_fields(expert, [("finding", finding)])}'
            f'{added}{_outcome(entry)}{more}</article>')


def _invitation(asset, review):
    invitation = review.get("invitation")
    if (isinstance(invitation, str) and invitation.strip() and invitation != asset
            and f"\n{invitation}\n" in f"\n{asset}\n"):
        return (f'<p class="asset">{_text(invitation)}</p>'
                f'<details><summary>Full material</summary><p>{_text(asset)}</p></details>')
    return f'<p class="asset">{_text(asset)}</p>'


def render(state: dict) -> str:
    """Keep the latest decision distinct from the last approved rehearsal."""
    history = [e for e in state.get("history") or [] if isinstance(e, dict)]
    sources = [s for s in state.get("sources") or [] if isinstance(s, dict)]
    refs = {s["id"]: i for i, s in enumerate(sources, 1) if isinstance(s.get("id"), str)}
    last = history[-1] if history else {}
    move = last.get("move") or {}
    latest = _text(move.get("title") or (_label(last) if last else "No decisions recorded"))
    context = _fields(last.get("review") or {}, [("reason", "Review")])
    context += _fields(last.get("expert") or {}, [("finding", "Expert finding")])
    if move.get("action") == "stop":
        context += _fields(move, [("access", "Access needed")])
    remaining = _resources(state.get("remaining") or {}) or "Unknown"
    limits = _resources(state.get("limits") or {}) or "Unknown"
    cap = _resources((state.get("pending") or {}).get("cap") or {})
    held = f"<h3>Held for pending attempt</h3><p>{cap}</p>" if cap else ""
    work = jump = ""
    featured = None
    for i, entry in reversed(list(enumerate(history, 1))):
        draft = entry.get("move") or {}
        if (draft.get("action") == "attempt" and draft.get("asset")
                and (entry.get("review") or {}).get("approved") is True):
            featured = i
            work = (f'<section class="work" id="work"><div><small>Last approved rehearsal · Step {i:02d}</small>'
                    f'<h2>{_text(draft.get("title"))}</h2><h3>Invitation</h3>'
                    f'{_invitation(draft["asset"], entry["review"])}{_outcome(entry)}</div>'
                    f'<aside>{_fields(draft, _ROUTE)}{_citations(draft.get("evidence"), refs)}</aside></section>')
            jump = '<a href="#work">Invitation</a>'
            break
    timeline = "".join(_step(i, entry, refs, i == featured) for i, entry in enumerate(history, 1))
    evidence = "".join(_source(i, s) for i, s in enumerate(sources, 1))
    brief = _fields(state, [("goal", "Goal"), ("gaps", "Evidence gaps")])
    if brief:
        brief = f'<details><summary>Goal and evidence gaps</summary>{brief}</details>'
    return _HEAD + f"""<body id="top"><header><h1>Icarus · Growth team</h1>
<span class="tag">Private simulation · {_text(state.get("status") or "Status unknown")}</span></header>
<main><div class="hero"><div><small>Latest decision · {_label(last) if last else "Pending"}</small>
<h2>{latest}</h2><p>{_text(move.get("reason"))}</p>{context}
</div><aside><small>Remaining</small><p>{remaining}</p>{held}<h3>Starting limits</h3><p>{limits}</p></aside></div>
<nav>{jump}<a href="#history">Decisions ({len(history)})</a><a href="#sources">Sources ({len(sources)})</a></nav>
{brief}{work}<section id="history"><h2>Decision history</h2>{timeline}</section>
<section id="sources"><h2>Sources</h2>{evidence}</section></main>
<footer><span>Simulated responses only. No live results or spending.</span>
<span>{_text(state.get("id"))}</span><a href="#top">Back to top ↑</a></footer></body></html>"""
