"""Offline Search Console observations and saved SearXNG query results."""
from collections import Counter, defaultdict
from copy import deepcopy
import json
import re

from .. import pieces, work
from ..evidence import Stop, digest, need, nonempty, public_text
from ..operators import seo
from .common import match_phrases

GSC = "https://developers.google.com/webmaster-tools/v1/how-tos/all-your-data"
SEARX = "https://docs.searxng.org/dev/search_api.html"


def demo():
    site = "https://fold.example"
    return dict(
        goal="Help a first-time zine maker preview the page order for one folded booklet.",
        domain="fold.example", destination=site+"/preview", cta="Preview page order", title_limit=55,
        facts=[dict(url=site+"/preview", claim="Entering the page count shows which pages share each side of a sheet.")],
        pages=[dict(url=site+"/guide", title="Binding basics", public=True, status=200, noindex=False)],
        gsc=[dict(page=site+"/guide", query="fold home", clicks=285, impressions=300, position=1),
             dict(page=site+"/guide", query="booklet page order", clicks=2, impressions=140, position=5.5)],
        serps=[
            dict(query="booklet page order", suggestions=["booklet price", "booklet page pairs"],
                 results=[dict(url=site+"/guide"), dict(url="https://bind.example/a", title="Booklet page pairs"),
                          dict(url="https://shop.example/x"), dict(url="https://shop.example/y")]),
            dict(query="zine layouts", results=[dict(url="https://bind.example/b"),
                 dict(url=site+"/layout"), dict(url="https://print.example/z", title="Booklet page pairs for a zine")]),
            dict(query="paper cost", results=[dict(url="https://shop.example/z")])])


def _term(value):
    need(nonempty(value) and re.fullmatch(r"[\w '’+&?-]{1,150}", value)
         and not re.search(r"mm_live_|\d{8,}", value, re.I)
         and 0 < len(re.findall(r"[^\W_]+", value)) <= 50, "Use short, sanitized public search phrases.")
    return " ".join(value.split()).casefold()


def _ours(host, domain):
    return host == domain or host.endswith("."+domain)


def _page_key(url):
    key = seo.source_key(url)
    return (key[0].removeprefix("www."), *key[1:]) if isinstance(key, tuple) else key


def _observations(data, domain):
    """Join by exact public page URL. Raw API keys follow the supplied dimension order."""
    raw = data.get("pages", [])
    facts = data.get("facts", [])
    need(isinstance(facts, list) and all(isinstance(f, dict) for f in facts), "Supply a list of public facts.")
    for fact in facts:
        seo._key(fact.get("url"))
    seo.suppressed_sources([dict(pages=raw, destination=data.get("destination"))], [])
    withheld = {_page_key(p.get("url")) for p in raw if p.get("public") is not True}
    withheld.discard(None)
    pages = [deepcopy(p) for p in raw if p.get("public") is True]
    need(all(_page_key(p.get("url")) not in withheld for p in pages+facts)
         and _page_key(data.get("destination")) not in withheld, "Resolve conflicting page permissions.")
    by_url = {}
    for page in pages:
        url = page.get("url")
        need(_ours(seo._key(url)[0], domain), "Check the property for each public page.")
        by_url[url] = page
    report = data.get("gsc", [])
    dims = None
    if isinstance(report, dict):
        dims = report.get("dimensions")
        need("error" not in report and dims in (["query", "page"], ["page", "query"]),
             "Check the Search Console response and page and query dimension order.")
        report = report.get("rows")
    need(isinstance(report, list) and len(report) <= 1000, "Supply up to 1000 page-query rows.")
    unmatched = 0
    for row in report:
        need(isinstance(row, dict), "Check Search Console rows.")
        if dims:
            keys = row.get("keys")
            need(isinstance(keys, list) and len(keys) == 2, "Check Search Console dimension keys.")
            row = dict(row, **dict(zip(dims, keys)))
        need(nonempty(row.get("page")), "Include a page URL on each Search Console row.")
        page = by_url.get(row["page"])
        if page is None:
            unmatched += 1
            continue
        item = {k: row.get(k) for k in ("query", "impressions", "clicks", "position")}
        for key in ("impressions", "clicks"):
            if type(item[key]) is float and item[key].is_integer():
                item[key] = int(item[key])
        need(isinstance(page.setdefault("queries", []), list), "Check page queries.")
        page["queries"].append(item)
    ranked, holds = seo._analyze(pages)
    keywords, eligible = {}, defaultdict(list)
    for gap, views, url, query, _, _, position in ranked:
        term = _term(query)
        eligible[url].append(dict(query=query, impressions=views, clicks=views-gap, position=position))
        if term not in keywords:
            keywords[term] = dict(keyword=query, page=url, clicks=views-gap, impressions=views,
                                  position=position, unclicked=gap, pages=0)
        keywords[term]["pages"] += 1
    baseline = max(ranked, key=lambda r: r[1])[3] if ranked else None
    counts = dict(unmatched_rows=unmatched, withheld_pages=len(raw)-len(pages), holds=len(holds),
                  eligible_pairs=len(ranked), distinct_queries=len(keywords))
    selected = [dict(by_url[url], queries=rows) for url, rows in eligible.items()]
    return selected, keywords, counts, baseline, withheld


def _results(serps, domain, measured, withheld):
    need(isinstance(serps, list) and len(serps) <= 50, "Use up to 50 saved query responses.")
    seeds, suggestions, titles, origins = [], {}, [], []
    shared, appearances, raw = defaultdict(list), defaultdict(list), Counter()
    coverage = dict(captures=len(serps), with_target=0, empty=0, skipped_urls=0, partial=0, truncated=0)
    for capture in serps:
        need(isinstance(capture, dict) and "error" not in capture
             and all(isinstance(capture.get(key, []), list) for key in ("suggestions", "unresponsive_engines"))
             and isinstance(capture.get("results"), list), "Check the saved SearXNG JSON.")
        seed = _term(capture.get("query"))
        need(seed not in seeds, "Supply one capture per distinct query.")
        seeds.append(seed)
        coverage["partial"] += bool(capture.get("unresponsive_engines"))
        coverage["truncated"] += len(capture["results"]) > 10
        for phrase in capture.get("suggestions", []):
            suggestions.setdefault(_term(phrase), seed)
        external, found = set(), False
        for result in capture["results"][:10]:
            url = result.get("url") if isinstance(result, dict) else None
            try:
                link = "https:"+url[5:] if isinstance(url, str) and url.startswith("http:") else url
                host = seo._key(link)[0]
                if withheld and _page_key(link) in withheld:
                    coverage["skipped_urls"] += 1
                    continue
            except Stop:
                coverage["skipped_urls"] += 1
                continue
            if _ours(host, domain):
                found = True
                continue
            host = host.removeprefix("www.")
            raw[host] += 1
            external.add(host)
            if nonempty(result.get("title")):
                titles.append(result["title"][:500])
                origins.append((host, seed))
        coverage["empty"] += not (found or external)
        coverage["with_target"] += found
        for host in external:
            appearances[host].append(seed)
            if found:
                shared[host].append(seed)
    competitors = [dict(domain=h, overlap=len(queries), queries=queries) for h, queries in shared.items()]
    competitors.sort(key=lambda x: (-x["overlap"], x["domain"]))
    new = [s for s in suggestions if s not in measured and s not in seeds]
    coverage["omitted_suggestions"] = max(0, len(new)-100)
    new = new[:100]
    matches, title_seeds = defaultdict(set), defaultdict(set)
    if titles:
        # At most 500 titles and 150 phrases, regardless of the number of suggestions.
        for i, phrases in match_phrases(titles, seeds+new).items():
            host, seed = origins[i]
            if seed in phrases:
                title_seeds[host].add(seed)
            for phrase in phrases:
                matches[phrase].add(host)
    ideas = [dict(keyword=s, seed=suggestions[s], title_count=len(matches[s]),
                  title_hosts=sorted(matches[s])[:5]) for s in new]
    ideas.sort(key=lambda x: -x["title_count"])
    research = []
    if not coverage["with_target"]:
        research = [dict(host=h, queries=qs, title_queries=sorted(title_seeds[h]))
                    for h, qs in appearances.items()]
        research.sort(key=lambda x: (-len(x["title_queries"]), -len(x["queries"]), x["host"]))
    coverage.update(shared_hosts=len(competitors), new_suggestions=len(ideas))
    baseline = dict(most_result_rows=raw.most_common(1)[0][0] if raw else None,
                    first_new_suggestion=new[0] if new else None)
    return competitors[:10], ideas[:10], coverage, baseline, research[:10]


def run(data):
    need(isinstance(data, dict) and nonempty(data.get("domain")) and data.keys() <= {
        "goal", "question", "domain", "pages", "gsc", "serps", "cta", "destination", "title_limit", "facts"
    }, "Check the target domain and search input fields.")
    domain = data["domain"].lower().removeprefix("www.")
    need(seo._key("https://"+domain)[0] == domain, "Use the bare target domain.")
    pages, measured, counts, popular, withheld = _observations(data, domain)
    serps = data.get("serps", [])
    competitors, ideas, coverage, baseline, research = _results(serps, domain, measured, withheld)
    keywords = list(measured.values())[:10]
    report = dict(domain=domain, keywords=keywords, ideas=ideas, competitors=competitors,
                  coverage=dict(counts, **coverage), baseline=dict(baseline, most_impressions=popular),
                  research_hosts=research)
    public_text(report)
    if not (keywords or ideas or competitors):
        report["blocked"] = "No eligible queries, new suggestions or shared result hosts."
        return dict(report=report, brief=None)

    sources, jobs = [], []

    def source(url, inputs, facts):
        claim = (f"Saved data for {domain} (SHA-256 {digest(inputs)}). URL describes format only. "
                 "Up to ten per list. " + json.dumps(facts, ensure_ascii=False))
        sources.append(dict(url=url, claim=claim))

    route = {k: data[k] for k in ("cta", "destination") if k in data}
    if keywords:
        source(GSC, pages, dict(counts, priority_page_per_query=keywords))
        jobs.append(dict(operator="seo", question="Which page and query should we check first?",
                         data=dict(pages=pages, **route)))
    if serps:
        sample = [dict(row, queries=row["queries"][:3]) for row in competitors]
        source(SEARX, serps, dict(coverage, suggestions=ideas, shared_top_ten=sample))
    gaps = ("Suggestions and matching title hosts give ideas only. Overlap counts distinct queries "
            "with both hosts in the first ten results. Volume, product rivalry and first uses are unknown.")
    copy = dict(gaps=gaps)
    if "title_limit" in data:
        copy["production"] = dict(anchor_text=route.get("cta"), destination=route.get("destination"),
                                  title_limit=data["title_limit"])
        pieces.setup("search_copy", copy["production"])
    jobs.append(dict(operator="search_copy", after=len(jobs), data=copy,
                     question=data.get("question", "What opening answer and next step fit the search intent?")))
    brief = dict(goal=data.get("goal"), sources=sources+data.get("facts", []), jobs=jobs)
    work.prepare(brief)
    return dict(report=report, brief=brief)
