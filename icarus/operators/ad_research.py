"""Private competitor-creative comparison over permitted observations only."""
from collections import defaultdict
from datetime import date

from ..evidence import Stop, need, nonempty, valid_url, validate_sources
from ._fog import norm_text, UnionFind
from .seo import source_key

ID = "ad_research"
DESCRIPTION = ("Compare cited ad observations within one placement and market. "
               "Request an original creative test when an angle repeats across advertisers. "
               "Needs ads, platform, market, first_use and destination.")
_CORE = "https://github.com/coreyhaines31/marketingskills/blob/64d38bd2457a813a7c8db1f2f7d0a0cd87bdecb1/skills/"
_ARCHIVE = "https://github.com/Paularossi/AdDownloader/blob/a682599b2507262416a438e3933d1cae24252a73/AdDownloader/"
SOURCES = (_CORE + "reverse-engineer-marketing/SKILL.md#L130", _CORE + "ad-creative/SKILL.md",
           _ARCHIVE + "adlib_api.py", _ARCHIVE + "analysis.py#L25-L54")


def _label(value, limit=100):
    need(nonempty(value) and value.isprintable() and len(value) <= limit
         and norm_text(value).isprintable() and norm_text(value) not in {"", "unknown"},
         "Supply explicit, short labels for ad research.")
    return norm_text(value)


def _day(value):
    try:
        day = date.fromisoformat(value)
    except (ValueError, TypeError):
        raise Stop("Check observation dates. Use YYYY-MM-DD.") from None
    need(day.isoformat() == value, "Use YYYY-MM-DD for observations.")
    return day


def _independent(pairs):
    """Find the most examples with no shared advertiser or creative family."""
    by_owner = defaultdict(set)
    for owner, family in pairs:
        by_owner[owner].add(family)
    matched = {}

    def place(owner, seen):
        for family in sorted(by_owner[owner]):
            if family in seen:
                continue
            seen.add(family)
            if family not in matched or place(matched[family], seen):
                matched[family] = owner
                return True
        return False

    for owner in sorted(by_owner):
        place(owner, set())
    return sorted(pairs[owner, family] for family, owner in matched.items())


def run(brief, data, ask):
    ads = data.get("ads", [])
    need(data.keys() <= {"platform", "market", "ads", "destination", "first_use"}
         and isinstance(ads, list) and len(ads) <= 60,
         "Use up to 60 ad observations for one placement and market.")
    if not ads:
        return dict(challenge=True, source_ids=[], artifacts=[],
                    finding="No ad observations supplied. Competitor activity is unknown.",
                    work="Supply permitted snapshots with advertiser, creative family, angle and dates.")
    market = _label(data.get("market"))
    _label(data.get("platform"))
    placement = f"{data['platform'].strip()} · {data['market'].strip()}"
    today = _day(str(brief.get("as_of", ""))[:10])
    event, route = data.get("first_use"), data.get("destination")
    if event is not None:
        _label(event, 160)
    if route is not None:
        try:
            need(valid_url(route).startswith("https://") and len(route) <= 350,
                 "Supply a short HTTPS trial destination.")
        except ValueError:
            raise Stop("Malformed trial destination.") from None

    validate_sources(brief["sources"])
    sources = {s["id"]: s for s in brief["sources"]
               if s["url"] != "https://excluded.invalid/" + s["id"]}
    refs, pages, labels, spans, notes = set(), set(), {}, {}, []
    groups = defaultdict(dict)
    identities, records = UnionFind(), []
    for ad in ads:
        need(isinstance(ad, dict) and ad.keys() <= {"source_id", "advertiser", "family", "angle",
                                                    "first_seen", "last_seen", "advertiser_id", "asset_id"}, "Check the ad fields.")
        sid = ad.get("source_id")
        need(nonempty(sid) and sid in sources and sid not in refs,
             "Use a distinct, eligible source ID for every ad.")
        page = source_key(sources[sid]["url"])
        need(page not in pages, "Use one snapshot per ad. Merge tracking aliases.")
        pages.add(page)
        refs.add(sid)
        raw_market = sources[sid].get("market", "unknown")
        need(nonempty(raw_market), "Check the source market.")
        source_market = norm_text(raw_market)
        if source_market not in (market, "unknown"):
            notes.append(f"{sid} · different market")
            continue
        owner, family, angle = (_label(ad.get(k)) for k in ("advertiser", "family", "angle"))
        if any(ad.get(k) is None for k in ("first_seen", "last_seen")):
            notes.append(f"{sid} · missing observation dates")
            continue
        first, last = _day(ad["first_seen"]), _day(ad["last_seen"])
        need(first <= last <= today, "Check reversed or future observation dates.")
        if (today - last).days > 30:
            notes.append(f"{sid} · last seen over 30 days ago")
            continue
        need(labels.setdefault(family, angle) == angle, "Resolve conflicting angle labels for one family.")
        spans[sid] = ((last - first).days, angle)
        # Merge aliases transitively. A renamed advertiser or reused file is not new evidence.
        for key, label in (("advertiser_id", owner), ("asset_id", family)):
            if key in ad:
                identities.union(key+":"+label, key+"#"+_label(ad[key],160))
        records.append((sid, angle, owner, family))
        notes.append(f"{sid} · {angle} · {owner} / {family} · {first} to {last}")

    resolved = {}
    for sid, angle, owner, family in records:
        pair = identities.find("advertiser_id:"+owner), identities.find("asset_id:"+family)
        need(resolved.setdefault(pair[1], angle) == angle,
             "Resolve conflicting labels for the same media before comparing ads.")
        groups[angle][pair] = min(sid, groups[angle].get(pair, sid))
    lines, leaders = [], {}
    if spans:
        longest = min(spans, key=lambda s: (-spans[s][0], s))
        days, label = spans[longest]
        lines.append(f"Longest recent observation span · {longest} · {label} · {days} elapsed days. "
                     "Snapshots cannot establish continuous delivery, spend or results.")
    for angle, pairs in sorted(groups.items()):
        selected = _independent(pairs)
        lines.append(f"{angle} · {len(selected)} distinct advertiser and family pairs "
                     f"without reuse ({', '.join(selected)})")
        if len(selected) >= 2:
            leaders[angle] = selected
    report = dict(title=f"Ad observations · {placement} · {today}",
                  body="\n".join(lines + sorted(notes)))
    best = max(map(len, leaders.values()), default=0)
    top = [angle for angle in leaders if len(leaders[angle]) == best]
    if len(top) != 1:
        return dict(challenge=True, source_ids=sorted(refs), artifacts=[report],
                    finding=("Several angles have equal support." if top else
                             "No repeated angle with distinct advertisers and creative families."),
                    work="Check audience fit and supply more comparable observations from the last "
                         "30 days. A long observation span alone cannot establish acquisition.")

    angle, = top
    finding = (f"{placement} · {best} distinct advertisers used “{angle}” with different creative "
               "families. Competitor outcomes are unknown.")
    control = "an unembellished product demonstration"
    if "demo" in angle:
        control = "a plain statement of the user need"
    plan = (f"Private creative brief · {placement}\n"
            f"Compare an opening using “{angle}” with {control}. "
            "Use original material and the same fictional example in both. Show the first action "
            "and what the product does next. Keep format, audience, offer and invitation identical.\n"
            f"Trial link · {route or 'supply an approved link'}\n"
            f"First use · {event or 'define a completed product action'}\n"
            "Before release, confirm rights, account access, tracking and a spend ceiling. "
            "After separate approval, randomize equal-budget arms over the same dates. "
            "Compare cost per unique new user completing the action within 48 hours per arm. "
            "Hold for missing attribution, zero starts or inconclusive results. "
            "Repeat a lower-cost result on fresh traffic before expanding.")
    return dict(finding=finding, challenge=not (route and event), source_ids=sorted(refs),
                work=("Give the attached comparison to paid for one private draft per arm. "
                      "Split the shared budget across both jobs."
                      if route and event else "Supply a trial destination and observable first use."),
                artifacts=[report, dict(title="Creative test proposal", body=plan)])
