"""Private, offline review of ranked creator inquiries."""
from base64 import b64encode
from hashlib import sha256
from html import escape
from urllib.parse import urlsplit

from .evidence import Stop, valid_url


_STYLE = """
:root{--ink:#24241f;--red:#ab3522;--muted:#635e54;--rule:#d6d0c4;--paper:#fffdf7}
*{box-sizing:border-box;min-width:0}
body{background:#f8f5ec;color:var(--ink);font:1rem/1.5 system-ui,sans-serif;
 margin:auto;max-width:72rem;padding:0 clamp(1rem,4vw,3rem) 4rem;overflow-wrap:anywhere}
h1,h2,p,dl,dd{margin:0}
h1,h2,.name,.brand{font:normal 1.6rem/1.12 Georgia,serif;letter-spacing:-.025em}
h1{font-size:clamp(2.4rem,5vw,4rem);max-width:23ch;line-height:1.03;margin-bottom:1rem}
h2{font-size:2rem}
a{color:var(--red);text-underline-offset:.22em}
:focus-visible{outline:3px solid var(--red);outline-offset:3px}
.bar,.heading,.field,.links{display:flex;align-items:center;justify-content:space-between;
 flex-wrap:wrap;gap:.4rem 1rem}
.bar,.heading{border-bottom:2px solid var(--ink);padding:1.1rem 0}
.brand{font-size:1.35rem}
.brand b,.state,.rank{color:var(--red)}
.bar small,.heading span,.context{font-size:.9rem;color:var(--muted)}
.overview,.review{display:grid;grid-template-columns:2fr 1fr;gap:clamp(1rem,4vw,3rem)}
.overview{padding:2rem 0 1.5rem}
.overview p{max-width:64ch;font-size:1.06rem}
.context{border-left:2px solid var(--red);padding-left:1.4rem;align-self:center}
.context dd{font-size:1rem;color:var(--ink);font-weight:600;margin-bottom:.6rem}
.context dl{display:grid;grid-template-columns:1fr 1fr;gap:.25rem .75rem}
.context dl div:first-child{grid-column:1/-1}
.assignment,.brief{border-top:1px solid var(--rule)}
.assignment p,.copytext,dd{white-space:pre-wrap}
.assignment p{padding:.3rem 0 1.25rem;max-width:76ch}
summary,button{cursor:pointer}
summary{padding:.8rem 0;font-weight:600}
summary::marker{color:var(--red)}
.creator{border-bottom:1px solid var(--rule)}
.creator>summary{list-style:none;display:grid;grid-template-columns:2.5rem 1fr 1.3fr 1.6rem;
 gap:1rem;align-items:center;padding:1.25rem .6rem;font-weight:400}
.creator>summary::-webkit-details-marker{display:none}
.creator>summary:hover,.creator[open]>summary{background:#f1ecdf}
.rank{font:italic 1.45rem Georgia,serif;text-align:center}
.state,dt,.field strong{display:block;font:bold .78rem/1.5 system-ui,sans-serif;
 letter-spacing:.07em;text-transform:uppercase}
.toggle{color:var(--red);font-size:1.5rem;text-align:center}
.toggle:before{content:"+"}
.creator[open] .toggle:before{content:"−"}
.review{padding:1.5rem .6rem 2rem}
.inquiry{background:var(--paper);border:1px solid var(--rule);padding:0 1.3rem}
.field{padding-top:.65rem}
.copytext{padding:.4rem 0 1.25rem}
.copytext+.field{border-top:1px solid var(--rule)}
button{color:white;background:var(--ink);border:none;border-radius:.3rem;
 font:600 .88rem system-ui,sans-serif;min-height:2.75rem;padding:.6rem 1rem}
button:hover{background:var(--red)}
[role=status]{font-size:.9rem;color:var(--red)}
.links{justify-content:flex-start;margin-bottom:1rem}
.links a{padding:.45rem 0}
.notes dt{color:var(--muted);margin-bottom:.25rem}
.notes dd{margin-bottom:1rem}
@media(max-width:46rem){
 .overview,.review{grid-template-columns:1fr}
 .creator>summary{grid-template-columns:1.6rem 1fr 1.5rem;gap:.55rem}
 .step{grid-column:2}.toggle{grid-column:3;grid-row:1/3}
 .review{padding:.8rem 0}.inquiry{padding:0 .85rem}
 .context{padding-left:1rem}.name{font-size:1.35rem}
}
@media print{button,.toggle{display:none}details::details-content{content-visibility:visible}}
"""

_COPY = """
for (const button of document.querySelectorAll('[data-copy]')) {
  button.hidden = false;
  button.addEventListener('click', async () => {
    const field = button.parentElement;
    const text = field.nextElementSibling;
    const status = field.querySelector('[role=status]');
    status.textContent = '';
    try {
      await navigator.clipboard.writeText(text.textContent);
    } catch {
      const selection = window.getSelection();
      selection.selectAllChildren(text);
      let copied = false;
      try { copied = document.execCommand('copy'); } catch {}
      if (!copied) {
        status.textContent = 'Text selected. Use Copy on your device.';
        return;
      }
      selection.removeAllRanges();
    }
    status.textContent = 'Copied';
    setTimeout(() => { status.textContent = ''; }, 2500);
  });
}
"""


def _link(url, label):
    try:
        parts = urlsplit(valid_url(url))
        if parts.scheme != "https" or parts.username is not None or parts.port == 0:
            raise ValueError
    except (Stop, ValueError):
        return f'<span>{label} unavailable</span>'
    return f'<a href="{escape(url)}" target="_blank" rel="noopener noreferrer">{label}</a>'


def _field(label, value):
    return f"""<div class="field"><strong>{label}</strong><span role="status"></span>
<button data-copy type="button" hidden>Copy {label.lower()}</button></div>
<p class="copytext">{escape(value)}</p>"""


def _creator(rank, row):
    draft = row["draft"]
    subject = _field("Subject",draft["subject"]) if draft["subject"] else ""
    inquiry = (subject+_field("Message",draft["body"])
               if row["state"]=="Draft" else "<p>Inquiry withheld at this stage.</p>")
    observed = row.get("sample")
    source = _link(observed["source"],"View counts") if observed else ""
    evidence = (f'<dd>{escape(row["evidence"])}</dd>' if row.get("evidence") else "")
    return f"""<details class="creator"{' open' if rank == 1 else ''}>
<summary><span class="rank">{rank:02}</span><span class="name">{escape(row["name"])}</span>
<span class="step"><span class="state">{escape(row["id"])} · {escape(row["state"])}</span>
{escape(row["next_step"])}</span><span class="toggle" aria-hidden="true"></span></summary>
<div class="review"><div class="inquiry">
{inquiry}
<details class="brief"><summary>Production brief</summary>
{_field("Invitation", draft["invitation"])}
{_field("Instructions", draft["production"])}
</details></div>
<div class="notes"><div class="links">{_link(row["profile"], "Profile")}
{_link(row["example_url"], "Example")} {_link(row["contact_url"], "Contact source")} {source}</div>
<dl><dt>Contact</dt><dd>{escape(row["contact"])}</dd>
<dt>Evidence</dt><dd>{escape(row["example"])}</dd>{evidence}
<dt>Rates</dt><dd>{escape(row["rates"])}</dd>
<dt>Check first</dt><dd>{escape(row["caution"])}</dd></dl>
</div></div></details>"""


def render(spec, rows):
    """Keep the supplied rank order. The preview slot is for trusted, local markup."""
    script_hash = b64encode(sha256(_COPY.encode()).digest()).decode()
    dollars, cents = divmod(spec["ceiling_cents"], 100)
    roster = "".join(_creator(rank, row) for rank, row in enumerate(rows, 1))
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline';
 script-src 'sha256-{script_hash}'; img-src data:; media-src data:; form-action 'none'; base-uri 'none'">
<title>Icarus · Creator desk</title><style>{_STYLE}</style></head>
<body><main><header>
<div class="bar"><span class="brand"><b>Icarus</b> · Creator desk</span>
<small>Private review · This page sends no messages.</small></div>
<div class="overview"><div><h1>Who should we approach?</h1><p>{escape(spec["goal"])}</p></div>
<div class="context"><dl><div><dt>Sender</dt><dd>{escape(spec["sender"])}</dd></div>
<div><dt>Slots</dt><dd>{escape(str(spec["slots"]))}</dd></div>
<div><dt>Planning ceiling</dt><dd>${dollars:,}.{cents:02d}</dd></div></dl>
{_link(spec["destination"], "View destination")}</div></div>
<details class="assignment"><summary>Assignment</summary><p>{escape(spec["assignment"])}</p></details>
</header><!--PREVIEW-->
<div class="heading"><h2>Ranked creators</h2><span>{len(rows)} for review</span></div>
{roster or '<p>No inquiries to review.</p>'}
</main><script>{_COPY}</script></body></html>"""
