"""Search approved video metadata and compare reviewed creator and partner offers offline."""
from collections import Counter, defaultdict
from datetime import datetime
from fractions import Fraction
import re

from ..commitments import _cents, _usd
from ..evidence import Stop, need, nonempty, public_text
from ..observations import _count
from ..operators import creators
from ..operators._fog import UnionFind
from .common import match_phrases


def _id(value):
    need(nonempty(value) and re.fullmatch(r"[A-Za-z0-9_-]{1,128}", value),
         "Use opaque channel, video and media IDs.")
    return value


def _day(value):
    need(nonempty(value) and re.fullmatch("[0-9]{8}", value), "Use YYYYMMDD upload dates.")
    try:
        return datetime.strptime(value, "%Y%m%d").date()
    except ValueError:
        raise Stop("Check upload dates.") from None


def _profiles(data):
    profiles, excluded = data.get("profiles", {}), data.get("exclude")
    need(isinstance(profiles, dict) and isinstance(excluded, list),
         "Give a profile map and an explicit list of excluded channels.")
    owners, blocked = {}, {_id(x) for x in excluded}
    for key, row in profiles.items():
        need(isinstance(row, dict) and row.keys() <= {"aliases", "opted_out", "observation", "quote", "partner"}
             and type(row.get("opted_out", False)) is bool and isinstance(row.get("aliases", []), list),
             "Check reviewed profiles and opt-outs.")
        for alias in [_id(key), *row.get("aliases", [])]:
            need(_id(alias) not in owners, "Reconcile overlapping profiles and aliases.")
            owners[alias] = key
        if row.get("opted_out"):
            blocked.add(key)
    return profiles, owners, {owners.get(x, x) for x in blocked}


def _sample(data, owners, blocked, counts):
    entries, topics = data.get("entries", []), data.get("topics")
    need(isinstance(entries, list), "Supply a list of yt-dlp records.")
    if not entries:
        return {}
    start, end = _day(data.get("since")), _day(data.get("through"))
    need(start <= end and isinstance(topics, list) and 1 <= len(topics) <= 20
         and all(nonempty(t) and t.isprintable() and len(t) <= 80 and "@" not in t for t in topics),
         "Check the comparison window and topic phrases.")
    status, originals = data.get("status", {}), data.get("originals", {})
    need(isinstance(status, dict) and isinstance(originals, dict)
         and all(s in ("organic", "paid", "unknown") for s in status.values()),
         "Check reviewed post status and media references.")
    media = UnionFind()
    for post, original in originals.items():
        media.union(_id(post), _id(original))
    unique, groups = {}, Counter()
    for n, row in enumerate(entries, 1):
        need(isinstance(row, dict), "Check video records.")
        post, channel = _id(row.get("id")), _id(row.get("channel_id"))
        if post in unique:
            need(row == unique[post][2], "Reconcile conflicting snapshots for a video.")
            counts["duplicate"] += 1
            continue
        unique[post] = (n, owners.get(channel, channel), row)
        groups[media.find(post)] += 1

    samples, texts, positions = defaultdict(list), [], []
    for post, (n, owner, row) in unique.items():
        if owner in blocked or row.get("availability") != "public":
            counts["excluded"] += 1
        elif groups[media.find(post)] > 1:
            # Withhold the entire ambiguous group, even when a copy is paid or excluded.
            counts["shared_media"] += 1
        elif not start <= _day(row.get("upload_date")) <= end:
            counts["outside_window"] += 1
        elif status.get(post) != "organic":
            counts[status.get(post, "unknown")] += 1
        else:
            tags = [] if row.get("tags") is None else row["tags"]
            need(nonempty(row.get("title")) and isinstance(tags, list) and all(map(nonempty, tags)),
                 "Check video titles and tags.")
            for field in ("view_count", "channel_follower_count", "like_count", "comment_count"):
                if row.get(field) is not None:
                    _count(row[field])
            hits = set()
            samples[owner].append((n, row, hits))
            for text in (row["title"], *tags):
                texts.append(text)
                positions.append(hits)
    for pos, phrases in match_phrases(texts, topics).items():
        positions[pos].update(phrases)
    return samples


def _uses(uses):
    need(isinstance(uses, list) and all(u in creators._USES for u in uses)
         and len(uses) == len(set(uses)), "Check the usage terms.")
    return uses


def _quote(quote, required, cap, route):
    if quote is None:
        return {}, "no quote"
    need(isinstance(quote, dict) and quote.keys() <= {"asset_usd", "placement_usd", "rights_usd",
         "distribution", "dedicated_account", "quoted_uses"},
         "Check quote components and placement.")
    uses = _uses(quote.get("quoted_uses", []))
    scope = creators._scope(quote)
    asset, posting, rights = (quote.get(k) for k in ("asset_usd", "placement_usd", "rights_usd"))
    cents = sum(_cents(p) for p in (asset, posting, rights) if p is not None)
    if scope != route:
        return {}, {None:"distribution unknown", "production":"asset only",
                    "dedicated":"dedicated account", "placement":"creator placement"}[scope]
    if route == "production" and posting:
        return {}, "unexpected posting fee"
    if asset is None or rights is None or (route != "production" and posting is None):
        return {}, "incomplete price"
    if not set(required) <= set(uses):
        return {}, "missing usage terms"
    if cents > _cents(cap):
        return {}, "over cap"
    terms = f"USD {asset} production"
    if route != "production":
        terms += f" + {posting} " + ("placement" if route == "placement" else "dedicated posting")
    terms += f" + {rights} rights. Quoted uses " + (", ".join(uses) or "none")
    result = dict(quote_usd=_usd(cents), distribution=route == "placement", quoted_uses=uses, rights=terms)
    if route == "dedicated":
        result["dedicated_account"] = True
    return result, "in scope"


def _channel(sample, counts):
    matched = [(n, row, hits) for n, row, hits in sample if hits]
    counts["matched"] += len(matched)
    counts["off_topic"] += len(sample) - len(matched)
    if not matched:
        return
    rows = [row for _, row, _ in matched]
    tags = sorted(set.union(*(hits for _, _, hits in matched)))
    metrics = dict(tags=tags)
    if all(row.get("view_count") is not None for row in rows):
        metrics["views"] = [row["view_count"] for row in rows]
    if all(row.get(k) is not None for row in rows for k in ("like_count", "comment_count")):
        metrics.update(likes=sum(r["like_count"] for r in rows), comments=sum(r["comment_count"] for r in rows))
    followers = max(rows, key=lambda r:r["upload_date"]).get("channel_follower_count")
    record = dict(matched_rows=[n for n, _, _ in matched], organic=len(sample), followers=followers,
                  off_topic_rows=[n for n, _, hits in sample if not hits], topics=tags)
    return record, metrics


def _partner(row):
    need(isinstance(row, dict) and row.keys() <= {"members", "matched", "existing", "access", "exclusive"}
         and all(type(row.get(k)) in (bool, type(None)) for k in ("access", "exclusive")),
         "Check partner access and exclusivity.")
    counts = {k:_count(row.get(k)) for k in ("members", "matched", "existing")}
    n, matched, existing = counts.values()
    need(existing <= matched <= n, "Reconcile partner counts and known overlap.")
    hold = ("access unconfirmed" if row.get("access") is not True else
            "exclusivity conflict" if row.get("exclusive") is True else
            "exclusivity unknown" if row.get("exclusive") is None else "")
    return counts, dict(members=n, possible_nonusers=[matched-existing, n-existing], hold=hold)


def _best(rows, score, select=max):
    values = {k:result for k, v in rows.items() if (result := score(v)) is not None}
    best = select(values.values(), default=None)
    return [k for k, v in values.items() if v == best]


def run(data):
    need(isinstance(data, dict) and nonempty(data.get("goal")) and data.keys() <= {
         "goal", "topics", "entries", "since", "through", "status", "originals", "profiles",
         "exclude", "cap_usd", "required_uses", "route"}, "Check the talent brief and goal.")
    route = creators._route(data)
    profiles, owners, blocked = _profiles(data)
    cap, required = data.get("cap_usd", 0), _uses(data.get("required_uses", []))
    _cents(cap)
    counts = Counter()
    # A reviewed portfolio is independent of the creator's audience export.
    samples = _sample(data, owners, blocked, counts) if route == "placement" else {}
    sources, jobs, candidates = [], [], []
    channels, portfolios, measurements, offers, partners = {}, {}, {}, {}, {}

    def source(claim):
        sid = f"S{len(sources)+1}"
        sources.append(dict(url="https://evidence.invalid/talent/"+sid, claim=claim))
        return sid

    profile_ids = {owner:f"P{i}" for i, owner in enumerate(sorted(profiles), 1)}
    for owner in sorted((profiles.keys() | samples.keys()) - blocked):
        profile = profiles.get(owner, {})
        note = profile.get("observation", "")
        need(isinstance(note, str) and note.isprintable() and len(note) <= 350 and "@" not in note
             and "://" not in note, "Use a short reviewed observation without contacts or links.")
        channel = _channel(samples.get(owner, []), counts) if route == "placement" else None
        portfolio = route != "placement" and nonempty(note)
        terms = profile.get("quote")
        quote, reason = _quote(terms if channel or portfolio else None, required, cap, route)
        if portfolio:
            sid = source(note)
            metrics = {}
            portfolios[sid] = dict(profile=profile_ids[owner], review=reason, quote_usd=quote.get("quote_usd"))
        elif channel:
            record, metrics = channel
            record.update(creators._estimate(dict(metrics, **quote)))
            hits = len(record["matched_rows"])
            claim = (f"{note} Matched {', '.join(record['topics'])} on {hits} of {record['organic']} "
                     f"unique organic posts from {data['since']} to {data['through']}. "
                     f"Matched median views {record['median_views'] if 'views' in metrics else 'unknown'}. "
                     f"Placement review — {reason}.").strip()
            if quote:
                claim += f" Complete placement quote USD {quote['quote_usd']}. Budget belongs to deal review."
            sid = source(claim)
            channels[sid] = dict(record, placement=reason, asset_usd=(terms or {}).get("asset_usd"),
                                 quote_usd=quote.get("quote_usd"),
                                 profile=profile_ids.get(owner))
            if "views" in metrics:
                need(hits <= 100, "Use at most 100 comparable videos per channel.")
                measurements[sid] = dict(views=metrics["views"], fee_separate=bool(terms),
                                         distribution=(terms or {}).get("distribution"))
                if record["followers"] is not None:
                    measurements[sid]["followers"] = record["followers"]
        if quote:
            label = "Creator " if portfolio else "Channel "
            candidate = dict(name=label+sid, source_id=sid, **metrics, **quote)
            creators._check(candidate, {sid})
            candidates.append(candidate)
        if "partner" in profile:
            audience, summary = _partner(profile["partner"])
            offers[profile_ids[owner]] = summary
            if not summary["hold"]:
                sid = source(f"{note} Reviewed nonexclusive slot confirmed. "
                             "Audience counts do not establish delivery or first use.")
                summary["source_id"] = sid
                partners[sid] = audience

    need(len(channels) + len(portfolios) <= 20 and len(offers) <= 60, "Split the reviewed batch.")
    if channels:
        scout = dict(source_ids=list(channels))
        if measurements:
            scout["measurements"] = measurements
        jobs.append(dict(operator="creator_scout", question="Which audiences merit closer review?", data=scout))
    if portfolios:
        jobs.append(dict(operator="creator_scout", question=f"Whose work suits {creators._ROUTES[route]}?",
                         data=dict(source_ids=list(portfolios))))
    if candidates:
        jobs.append(dict(operator="creators", question=f"Which offer merits a trial for {creators._ROUTES[route]}?", cash=cap,
                         data=dict(candidates=candidates, required_uses=required, route=route)))
    if partners:
        jobs.append(dict(operator="partnerships", question="Which nonexclusive slot merits a test?",
                         data=dict(source_ids=list(partners), measurements=partners)))

    def repeat(c):
        hits = len(c["matched_rows"])
        return (Fraction(hits, c["organic"]), hits) if hits >= 2 else None

    comparison = dict(repeated_topic=_best(channels, repeat),
                      followers=_best(channels, lambda c:c["followers"]),
                      median_views=_best(channels, lambda c:c["median_views"]),
                      influencex=_best(channels, lambda c:c["discovery_score"]),
                      cheapest_asset=_best(channels, lambda c:c["asset_usd"], min),
                      cheapest_placement=_best(channels, lambda c:c["quote_usd"], min),
                      members=_best(offers, lambda o:o["members"]),
                      known_nonusers=_best(offers, lambda o:None if o["hold"] else o["possible_nonusers"][0]))
    report = dict(posts=dict(counts), channels=channels, partners=offers, comparison=comparison)
    if route != "placement":
        report.update(route=route, portfolios=portfolios)
        comparison["cheapest_"+route] = _best(portfolios, lambda p:p["quote_usd"], min)
    if channels and comparison["repeated_topic"]:
        scout["gaps"] = ("Highest repeat share among channels with at least two matched posts — "
                         + ", ".join(comparison["repeated_topic"]) + ". Audience fit is unverified.")
    brief = dict(goal=data["goal"], cash=cap if candidates else 0, jobs=jobs, sources=sources) if jobs else None
    return public_text(dict(report=report, brief=brief))


def demo():
    """Fictional workshop planning tool, ten saved video rows and two partner offers."""
    entries, status = [], {}
    for key, followers, views in (("drawer", 320, [510, 0, 600, 120000, 20]),
                                  ("shed", 9400, [2000, 600, 720, 800, 900])):
        for i, value in enumerate(views):
            post = key + str(i)
            title = "Build a jig" if i == 0 or key == "drawer" and i < 4 else "Shop tour"
            entries.append(dict(channel_id=key, id=post, title=title, availability="public",
                                upload_date=f"2026090{i+1}",
                                channel_follower_count=followers, view_count=value,
                                like_count=value//10, comment_count=value//100))
            status[post] = "paid" if i == 3 else "unknown" if i == 4 else "organic"
    return dict(goal="Help new woodworkers try the fictional jig planner.", topics=["build a jig"],
                since="20260901", through="20260930", entries=entries, status=status, exclude=[],
                cap_usd=90, required_uses=["repost"], profiles=dict(
                    drawer=dict(observation="A novice checks a cut using a paper template.",
                                quote=dict(distribution=True, asset_usd=35, placement_usd=40,
                                           rights_usd=5, quoted_uses=["repost"]),
                                partner=dict(access=True, exclusive=False, members=200, matched=150, existing=30)),
                    shed=dict(observation="A workshop tour includes one jig demonstration.",
                              quote=dict(distribution=False, asset_usd=25),
                              partner=dict(access=True, exclusive=True, members=1800, matched=1700, existing=1660))))
