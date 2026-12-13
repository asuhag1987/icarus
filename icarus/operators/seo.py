"""Rank supplied search observations. No crawling, model calls or site changes.

URL matching adapted from claude-seo page_checks.py, copyright 2026
agricidaniel (MIT, licenses/seo-MIT.txt). Limit inputs to public HTTPS
snapshots and preserve meaningful query strings, slash and escape differences.
"""
from html import escape
from ipaddress import ip_address
from urllib.parse import unquote, urlsplit

from ..evidence import Stop, need, nonempty, valid_url

ID = "seo"
DESCRIPTION = ("Rank organic page/query opportunities and draft a trial path. "
               "Supply public page snapshots with Search Console rows, destination and cta.")
SOURCES = (
    "https://github.com/AgriciDaniel/claude-seo/blob/7f969d9f7ad56af2bd3883b0f18280a009e2c60f/scripts/page_checks.py",
    "https://github.com/joshcarty/google-searchconsole/blob/9ab5a2651c3eb06d862d4b604babd84cbb7b48c0/src/searchconsole/query.py",
)


def _key(url):
    try:
        parsed = urlsplit(valid_url(url))
        host, port = parsed.hostname.rstrip("."), parsed.port
    except ValueError:
        raise Stop("Check the page or destination URL.") from None
    need(parsed.scheme == "https" and parsed.username is None and len(url) <= 350
         and url.isprintable() and port != 0 and not host.endswith((".local", ".localhost")),
         "Supply public HTTPS URLs without credentials.")
    try:
        need(ip_address(host).is_global, "Use public addresses only.")
    except ValueError:
        need("." in host and not host.split(".")[-1].isnumeric()
             and all(part and part.replace("-", "").isalnum()
                                for part in host.split(".")), "Use a public hostname.")
    kept = []
    for pair in parsed.query.split("&"):
        key = unquote(pair.split("=", 1)[0]).lower()
        if pair and not key.startswith("utm_") and key not in {"fbclid", "gclid", "mc_cid", "mc_eid", "_ga"}:
            kept.append(pair)
    return host, port or 443, parsed.path or "/", tuple(kept)


def _label(value, limit=150):
    need(nonempty(value) and value.isprintable() and len(value) <= limit, "Check SEO text fields.")
    return " ".join(value.split())


def _inspect(page, key):
    status, blocked = page.get("status"), page.get("noindex")
    need(status is None or type(status) is int and 100 <= status <= 599, "Check HTTP status.")
    need(blocked is None or type(blocked) is bool, "Check noindex.")
    if status != 200:
        return "Check HTTP status." if status is None else f"HTTP {status}. Inspect the final live URL."
    if blocked is not False:
        return ("Confirm noindex is intentional. Keep the restriction until reviewed." if blocked
                else "Check robots meta and X-Robots-Tag for noindex.")
    if page.get("selected_canonical") is not None and _key(page["selected_canonical"]) != key:
        return "Search engine selected a different canonical. Reconcile the indexed page before editing."
    if page.get("canonical") is not None and _key(page["canonical"]) != key:
        return "Different canonical. Verify the preferred page and use its own observations."


def _match(url):
    if not nonempty(url):
        return None
    try:
        return _key("https://" + url.split("://", 1)[1] if url.startswith("http://") else url)
    except Stop:
        # A URL can be valid in shared evidence but ineligible for ranking.
        return url.split("#", 1)[0]


def source_key(url):
    """Collapse attribution variants and fragments for evidence deduplication."""
    key = _match(url)
    if isinstance(key, tuple):
        host, port, path, params = key
        return host, port, unquote(path).rstrip("/"), params
    return key


def suppressed_sources(jobs, sources, blocked=()):
    """Withhold non-public pages even if also submitted as shared evidence."""
    private = {source_key(s["url"]) for s in sources if s["id"] in blocked}
    public = set()
    for job in jobs:
        public.add(source_key(job.get("destination")))
        pages = job.get("pages", [])
        need(isinstance(pages, list) and len(pages) <= 20, "Supply up to 20 pages.")
        for page in pages:
            need(isinstance(page, dict), "Supply page objects.")
            keys = public if page.get("public") is True else private
            keys.add(source_key(page.get("url")))
    private.discard(None)
    need(not private.intersection(public), "Resolve conflicting public permissions before using a page or trial URL.")
    return {s["id"] for s in sources if source_key(s["url"]) in private}


def _analyze(pages):
    seen, ranked, holds = set(), [], []
    for number, page in enumerate(pages, 1):
        need(isinstance(page, dict), "Supply page objects.")
        if page.get("public") is not True:
            holds.append(f"Page {number} withheld without public opt-in.")
            continue
        need(set(page) <= {"public", "url", "title", "status", "noindex", "canonical", "selected_canonical", "queries"},
             "Check page fields.")
        url = page.get("url")
        key = _key(url)
        need(key not in seen, "Supply a single snapshot per page.")
        seen.add(key)
        title = page.get("title")
        if title is not None and title != "":
            title = _label(title, 250)
        reason = _inspect(page, key)
        if reason:
            holds.append(f"{url} — {reason}")
            continue
        rows = page.get("queries", [])
        need(isinstance(rows, list) and len(rows) <= 50, "Supply up to 50 queries per page.")
        if not rows:
            holds.append(f"{url} — Supply page/query observations.")
        queries = set()
        for row in rows:
            need(isinstance(row, dict) and set(row) <= {"query", "clicks", "impressions", "position"},
                 "Check query fields.")
            query = _label(row.get("query"))
            need(query.casefold() not in queries, "Aggregate duplicate queries on each page.")
            queries.add(query.casefold())
            clicks, views, pos = (row.get(k) for k in ("clicks", "impressions", "position"))
            need(all(x is None or type(x) is int and 0 <= x <= 10**12 for x in (clicks, views))
                 and (pos is None or type(pos) in (int, float) and 1 <= pos <= 10**9),
                 "Check whole counts and average position.")
            if clicks is None or views is None:
                holds.append(f"{url} · {query} — Missing clicks or impressions.")
                continue
            need(clicks <= views, "Check clicks against impressions.")
            if not views:
                holds.append(f"{url} · {query} — Zero impressions. CTR unavailable.")
                continue
            metrics = (f"{clicks} clicks / {views} impressions · {clicks/views:.2%} CTR · "
                       f"average position {pos if pos is not None else 'unknown'}")
            ranked.append((views-clicks, views, url, query, metrics, title, pos))
    ranked.sort(key=lambda r: (-r[0], -r[1], r[2], r[3]))
    return ranked, holds


def run(brief, data, ask, *, edition=2):
    pages = data.get("pages", [])
    need(set(data) <= {"pages", "destination", "cta"} and isinstance(pages, list)
         and len(pages) <= 20, "Supply up to 20 pages, a destination and CTA.")
    destination, cta = data.get("destination"), data.get("cta")
    target = _key(destination) if destination is not None else None
    if cta is not None:
        cta = _label(cta, 100)
    suppressed_sources([data], [])
    ranked, holds = _analyze(pages)
    artifacts = []
    if holds:
        artifacts.append(dict(title=f"Review required · {len(holds)} exclusions",
                              body="\n".join(holds[:5])))
    if not ranked:
        return dict(finding=holds[0] if holds else "No public search observations supplied.",
                    work="Supply an opted-in public HTTP 200 page with noindex checked and "
                         "query-level clicks and positive impressions from one reporting window.",
                    challenge=True, source_ids=[], artifacts=artifacts)
    gap, _, url, query, metrics, title, position = ranked[0]
    finding = f"{url} · “{query}” · {metrics}. {gap} impressions without a click."
    order = [f"{u} · {q}\n{m} · {g} without a click" for g, _, u, q, m, _, _ in ranked[:3]]
    artifacts.insert(0, dict(title=f"Search priorities · showing {len(order)} of {len(ranked)}",
                             body="\n\n".join(order)))
    change = "Keep the title and test the invitation after the opening answer."
    if gap and (not title or query.casefold() not in title.casefold()):
        change = f"Check that the page answers this query before testing <title>{escape(query)}</title>."
    if edition >= 2:
        if position is None:
            change = "Check average position and search intent before proposing a title test."
        elif position > 10:
            change = "Review ranking, intent and the page's answer before testing a title. Compare similar positions."
        else:
            change = "Compare click rates at similar positions by device and market first. " + change
        if any(r[3].casefold() == query.casefold() for r in ranked[1:]):
            change += " Other pages also appear for this query. Compare their intent and canonical URLs."
    ready = bool(cta and target and target != _key(url))
    route = (f'After the first useful answer, place <a href="{escape(destination)}">{escape(cta)}</a>'
             if ready else "Supply an approved CTA and a distinct HTTPS trial destination.")
    check = ("Verify the selected canonical and indexing in URL Inspection. Test the link on mobile. "
             "After approval, change one element at a time. Compare equal windows after recrawl. "
             "Track organic entrances here through to each new user's first completed trial action. "
             "If clicks rise without first uses, check the trial path before expanding.")
    artifacts.insert(0, dict(title="Proposed page edit", body="\n\n".join((url, change, route, check))))
    summary = f"{change} {route}"
    if len(summary) > 1200:
        summary = "Review the proposed page edit and trial path in the draft."
    return dict(finding=finding, work=summary, challenge=not ready,
                source_ids=[], artifacts=artifacts)
