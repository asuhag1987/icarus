"""Offline ad discovery and a separate review of the team's own acquisition costs."""
import re
from datetime import timedelta
from urllib.parse import urlsplit

from .. import operators, work
from ..commitments import _cents, _usd
from ..evidence import Stop, need, nonempty, public_text, valid_url
from ..operators.ad_research import _day, _label
from .common import search


def _id(value):
    need(isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,48}", value),
         "Use short opaque string IDs.")
    return value


def _link(url, ad_id=None):
    try:
        p = urlsplit(valid_url(url))
    except ValueError:
        raise Stop("Malformed public link.") from None
    need(p.scheme == "https" and not p.fragment and len(url) <= 350
         and (not p.query or ad_id and p.query == "id=" + ad_id),
         "Use a stable public HTTPS link without tracking or credentials.")
    return url


def _run(job, today, sources=()):
    """Execute only existing deterministic paths. No writer or campaign access."""
    brief = dict(question=job["question"], as_of=today.isoformat(),
                 sources=[dict(s, id=f"S{i}") for i, s in enumerate(sources, 1)])
    return operators.perform(job["operator"], brief, job["data"], None)


def _archive(data):
    # One FTS document per text variant prevents combining unrelated versions.
    archive = data["archive"]
    need(isinstance(archive, dict) and set(archive) == {"data"} and isinstance(archive["data"], list),
         "Supply the selected AdDownloader data rows only. Remove paging and snapshot links.")
    rows, ids, texts = {}, [], []
    for row in archive["data"]:
        need(isinstance(row, dict) and set(row) <= {
            "id", "page_id", "ad_creative_bodies", "ad_creative_link_titles"},
            "Keep only ad and page IDs, creative bodies and link titles.")
        key = _id(row.get("id"))
        _id(row.get("page_id"))
        if key in rows:
            need(row == rows[key], "Reconcile different versions of the same archive ID.")
            continue
        rows[key] = row
        for field in ("ad_creative_bodies", "ad_creative_link_titles"):
            values = row.get(field, [])
            need(isinstance(values, list) and all(nonempty(v) for v in values),
                 "Use lists of ad texts or omit unavailable fields.")
            for text in values:
                ids.append(key)
                texts.append(text)
    stem = data.get("english", False)
    need(type(stem) is bool, "Choose whether to stem English words.")
    hits = search(texts, data.get("query"), stem=stem)
    ranked = list(dict.fromkeys(ids[i] for i in hits))
    literal = {k for k, t in zip(ids, texts) if data["query"].casefold() in t.casefold()}
    return rows, dict(unique_ads=len(rows), duplicates=len(archive["data"])-len(rows),
                      textless=len(rows)-len(set(ids)),
                      literal_matches=len(literal), ranked_ids=ranked)


def _creative(data, today, report, spec):
    rows, results = _archive(data)
    report["search"] = results
    reviews = data.get("review", {})
    need(isinstance(reviews, dict) and reviews.keys() <= rows.keys(),
         "Key reviewed observations by supplied ad ID.")
    market, platform = (_label(data.get(k)) for k in ("market", "platform"))
    observations, sources = [], []
    excluded = results["excluded"] = {}
    missing = results["needs_review"] = []
    results["sources"] = {}
    for key in results["ranked_ids"]:
        if key not in reviews:
            missing.append(key)
            continue
        r = reviews[key]
        if isinstance(r, dict) and set(r) == {"off_topic"} and r["off_topic"] is True:
            excluded[key] = "off topic"
            continue
        need(isinstance(r, dict) and set(r) <= {"market", "platform", "advertiser", "angle",
             "family", "asset_id", "first_seen", "last_seen", "url"}, "Check observation fields.")
        if (_label(r.get("market")), _label(r.get("platform"))) != (market, platform):
            excluded[key] = "different market or placement"
            continue
        first, last = (_day(r.get(k)) for k in ("first_seen", "last_seen"))
        need(first <= last <= today, "Check reversed or future observation dates.")
        if (today-last).days > 30:
            excluded[key] = "last seen over 30 days ago"
            continue
        label = {field: _label(r.get(field)) for field in ("advertiser", "angle", "family")}
        if "asset_id" in r:
            label["asset_id"] = _id(r["asset_id"])
        sid = f"S{len(sources)+1}"
        results["sources"][sid] = key
        sources.append(dict(url=_link(r.get("url"), key), market=data["market"],
                            claim=f"Reviewed {platform} ad {key} from {label['advertiser']}, "
                                  f"{label['family']} / {label['angle']}, seen {first} to {last}."))
        observations.append(dict(label, source_id=sid, advertiser_id=rows[key]["page_id"],
                                 first_seen=r["first_seen"], last_seen=r["last_seen"]))
    if missing or len(observations) > 60 or not observations:
        report["creative_hold"] = ("Review the matching IDs before comparing creative." if missing else
                                   "Narrow the search to 60 eligible ads." if observations else
                                   "No eligible ad observations.")
        return
    inputs = dict(market=data["market"], platform=data["platform"], ads=observations,
                  first_use=data.get("first_use"), destination=data.get("destination"))
    job = dict(operator="ad_research", question="Which opening repeats across advertisers?", data=inputs)
    result = _run(job, today, sources)
    report["ad_research"] = result
    if result["challenge"]:
        report["creative_hold"] = result["work"]
        return
    spec["sources"] = sources
    spec["jobs"].extend([job, dict(operator="ad_analysis", after=1, data=dict(production={}),
                                  question="Draft two original openings for the proposed test.")])


def _paid(data, today, report, spec):
    # Join the daily Singer spend rows to first uses measured separately in the product.
    own = data["owned"]
    need(isinstance(own, dict) and set(own) == {
        "currency", "complete", "comparable", "ads_insights", "starts"}
        and own["currency"] == "USD" and own["complete"] is True and own["comparable"] is True
        and isinstance(own["ads_insights"], list) and isinstance(own["starts"], dict)
        and 1 <= len(own["starts"]) <= 100 and today.toordinal() > 14,
        "Use complete, comparable USD data for up to 100 of your own ads.")
    _label(data.get("first_use"), 160)
    spend = {}
    for row in own["ads_insights"]:
        need(isinstance(row, dict) and set(row) == {"ad_id", "date_start", "date_stop", "spend"}
             and row["date_start"] == row["date_stop"], "Use one daily spend per ad and date.")
        pair = _id(row["ad_id"]), _day(row["date_start"])
        need(pair not in spend, "Duplicate spend for an ad and date.")
        spend[pair] = _cents(row["spend"])
    days = [today - timedelta(i) for i in range(14, 0, -1)]
    mix = dict(metric="cost_per_start", complete=True, comparable=True)
    for period, week in (("before", days[:7]), ("after", days[7:])):
        mix[period] = {}
        for key, starts in own["starts"].items():
            _id(key)
            need(isinstance(starts, dict) and len(starts) == 14 and
                 all((key, d) in spend and type(starts.get(d.isoformat())) is int
                     and 0 <= starts[d.isoformat()] <= 10**12 for d in week),
                 "Match each ad to fourteen full days of spend and measured first uses.")
            cents = sum(spend.pop((key, d)) for d in week)
            mix[period][key] = dict(spend_usd=_usd(cents), starts=sum(starts[d.isoformat()] for d in week))
    need(not spend, "Unmatched spend. Check dates and first-use coverage.")
    job = dict(operator="paid", question=f"Review cost per {data['first_use']} for the weeks ending "
               f"{days[6]} and {days[-1]} at the original spend shares.", data=dict(mix=mix))
    report["paid"] = _run(job, today)
    spec["jobs"].append(job)


def run(data):
    need(isinstance(data, dict) and nonempty(data.get("goal")) and ("archive" in data or "owned" in data)
         and set(data) <= {"goal", "as_of", "query", "english", "market", "platform", "archive",
                           "review", "first_use", "destination", "owned"},
         "Supply a goal with a selected ad archive or your own campaign measurements.")
    today = _day(data.get("as_of"))
    report, spec = dict(as_of=data["as_of"]), dict(goal=data["goal"], jobs=[])
    if "archive" in data:
        if "destination" in data:
            _link(data["destination"])
        _creative(data, today, report, spec)
    if "owned" in data:
        _paid(data, today, report, spec)
    if not spec["jobs"]:
        report["blocked"] = report["creative_hold"]
        return public_text(dict(report=report, brief=None))
    work.prepare(spec)
    return public_text(dict(report=report, brief=spec))


def demo():
    """Fictional hike planner. The account data are independent of the archive."""
    rows, review = [], {}
    for key, page, text, angle in (
        ("11", "81", "Plan hikes with a local map.", "start with a map"),
        ("12", "82", "Planning a hike? See your route.", "show the finish"),
        ("13", "83", "Hike farther with a plan.", "show the finish"),
    ):
        rows.append(dict(id=key, page_id=page, ad_creative_bodies=[text]))
        review[key] = dict(url="https://archive.example/"+key, market="CA", platform="Orbit feed",
                           advertiser="brand-"+page, family="cut-"+key, angle=angle,
                           first_seen="2026-12-05", last_seen="2026-12-13")
    own = dict(currency="USD", complete=True, comparable=True, ads_insights=[], starts={})
    for i in range(14):
        day = (_day("2026-11-30") + timedelta(i)).isoformat()
        for key, cost, starts in (("A", 2, 1), ("B", 8, 1)) if i < 7 else (("A", 8, 3), ("B", 2, 0)):
            own["ads_insights"].append(dict(ad_id=key, date_start=day, date_stop=day, spend=cost))
            own["starts"].setdefault(key, {})[day] = starts
    return dict(goal="Help hikers save a first route in a fictional planner.", as_of="2026-12-14",
                query="plan hikes", english=True, market="CA", platform="Orbit feed",
                destination="https://hikes.example/try", first_use="first saved route",
                archive=dict(data=rows), review=review, owned=own)
