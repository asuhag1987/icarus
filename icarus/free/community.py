"""Search approved, redacted public exports. Never collect, contact or post."""
from collections import Counter
from datetime import datetime, timezone
import re
from urllib.parse import urlsplit

from .. import observations, work
from ..evidence import Stop, digest, need, nonempty, public_text
from ..operators import _fog as fog, seo
from ..session import Pending
from .common import search


def _text(value, limit=500):
    need(nonempty(value) and len(value) <= limit and value.isprintable()
         and not re.search(r"@|(?<!\w)u/|https?://|www\.|<[#&]|\d{8,}", fog.norm_text(value)),
         "Use short, redacted public text without mentions, contact details or embedded URLs.")
    return value


def _page(url):
    seo._key(url)
    need(not any(c in url for c in "@?#"), "Use a canonical HTTPS page with no parameters.")
    return url


def _page_id(url):
    host, port, path, params = seo.source_key(_page(url))
    if host in ("reddit.com", "www.reddit.com", "old.reddit.com"):
        host = "reddit.com"
        match = re.match(r"(?i)^/r/[^/]+/comments/([a-z0-9]+)(?:/[^/]*)?(/[^/]+)?$", path)
        if match:
            path = match[1].lower() + (match[2] or "").lower()
    if host in ("discord.com", "discordapp.com") or host.endswith((".discord.com", ".discordapp.com")):
        host = "discord.com"
    return "url/"+digest((host, port, path, params))


def _server(url):
    address = urlsplit(url)
    host = address.hostname.rstrip(".")
    if host in ("discord.com", "discordapp.com") or host.endswith((".discord.com", ".discordapp.com")):
        match = re.fullmatch(r"/channels/([0-9]+)/[0-9]+/[0-9]+/?", address.path)
        need(match, "Use a reviewed public server message reference.")
        return match[1]


def _day(value):
    day = fog.parse_day(value)
    need(day and day.isoformat() == value, "Supply calendar dates as YYYY-MM-DD.")
    return day


def _key(value, prefix):
    need(isinstance(value, str) and re.fullmatch(prefix + r"[0-9]{1,7}", value),
         "Use consistent opaque voice and origin numbers across the export.")
    return value


def _record(platform, record):
    """Read just the approved text and UTC date from each reduced export."""
    key = "id"
    if platform == "reddit":
        need(isinstance(record, dict) and set(record) == {"data"}, "Supply redacted Reddit children.")
        record = record["data"]
        need(isinstance(record, dict) and set(record) == {"id", "title", "selftext", "created_utc"}
             and isinstance(record["selftext"], str) and type(record["created_utc"]) in (int, float)
             and 0 < record["created_utc"] < 10**10, "Check the reduced Reddit fields.")
        day = datetime.fromtimestamp(record["created_utc"], timezone.utc).date()
        parts = [_text(record["title"]), record["selftext"]]
    else:
        key, body, time = (("reviewId", "comment", "updateTime") if platform == "google"
                           else ("id", "content", "timestamp"))
        need(isinstance(record, dict) and set(record) == {key, body, time}
             and nonempty(record[time]), "Check the reduced export fields.")
        try:
            stamp = datetime.fromisoformat(record[time].replace("Z", "+00:00"))
            need(stamp.tzinfo, "Include the timestamp timezone.")
            day = stamp.astimezone(timezone.utc).date()
        except (ValueError, OverflowError):
            raise Stop("Check the export timestamp.") from None
        parts = [_text(record[body])]
    need(nonempty(record[key]), "Supply a local message reference.")
    return record[key], _text(" ".join(" ".join(parts).split())), day


def _read(rooms, groups):
    rows, withdrawn = [], set()
    for i, room in enumerate(rooms, 1):
        need(isinstance(room, dict) and set(room) <= {"platform", "venue", "channel", "export",
             "review", "placement"} and room.get("platform") in ("reddit", "discord", "google")
             and isinstance(room.get("export"), dict) and isinstance(room.get("review"), dict),
             "Supply a redacted room export and its review by post ID.")
        platform, export, review = room["platform"], room["export"], room["review"]
        if platform != "google":
            _text(room.get("venue"), 100)
        if platform == "reddit":
            need(set(export) == {"data"} and isinstance(export["data"], dict)
                 and set(export["data"]) == {"children"}, "Supply a reduced Reddit listing.")
            items = export["data"]["children"]
        elif platform == "discord":
            need(set(export) == {"messages"}, "Supply a reduced Discord messages export.")
            _text(room.get("channel"), 100)
            items = export["messages"]
        else:
            need(set(export) == {"reviews"} and set(room) == {"platform", "export", "review"},
                 "Use reduced Google reviews for listening only.")
            items = export["reviews"]
        need(isinstance(items, list), "Supply a list of messages.")
        seen, servers = set(), set()
        for j, item in enumerate(items, 1):
            key, text, day = _record(platform, item)
            row = review.get(key)
            need(key not in seen and isinstance(row, dict)
                 and set(row) <= {"url", "voice", "origin", "status", "theme"}
                 and (row.get("status") in ("open", "context", "withdrawn", "unreviewed")
                      or platform != "google" and row.get("status") == "discussion"),
                 "Match each message to one review with an explicit status.")
            seen.add(key)
            voice, origin = _key(row.get("voice"), "v"), _key(row.get("origin"), "o")
            url = _page(row.get("url"))
            address = urlsplit(url)
            if address.hostname in ("reddit.com", "www.reddit.com", "old.reddit.com"):
                need(platform == "reddit" and address.path.casefold().startswith(
                     "/"+room["venue"].casefold()+"/comments/"), "Check the source subreddit.")
            server = _server(url)
            if server:
                servers.add(server)
                need(platform == "discord" and len(servers) == 1, "Check the source Discord server.")
            if row["status"] == "withdrawn" or re.search(r"\[(?:deleted|removed)\]", text, re.I):
                withdrawn.add(voice)
            groups.union(voice, origin)
            groups.union(voice, "text/"+fog.norm_text(text))
            groups.union(voice, _page_id(url))
            rows.append(dict(row, day=day, text=text, platform=platform, room=i, ref=f"R{i}.{j}"))
        need(seen == set(review), "Check the message IDs against the review.")
    return rows, withdrawn


def _defer(**_):
    raise Pending()


def _screen(spec, job, day):
    """Use the real specialist's preflight. Stop at the first writing request."""
    single = work.prepare(dict(spec, jobs=[job]))
    return work.run_jobs(single, day, _defer)[0]


def _conversations(data, today, rows, denied, groups, spec, report):
    age = data.get("max_age_days", 30)
    need(type(age) is int and 0 <= age <= 365, "Check the discussion age limit.")
    rows = [r for r in rows if groups.find(r["voice"]) not in denied
            and 0 <= (today-r["day"]).days <= age]
    if "query" in data or "search" in data:
        query = _text(data.get("query"))
        texts = [r["text"] for r in rows]
        literal = [i for i, text in enumerate(texts) if query.casefold() in text.casefold()]
        exact, porter = search(texts, query), search(texts, query, stem=True)
        mode = data.get("search", "exact")
        need(mode in ("exact", "porter"), "Use exact or English porter search.")
        hits = exact if mode == "exact" else porter
        report["search"] = dict(literal=[rows[i]["ref"] for i in literal],
                                exact=[rows[i]["ref"] for i in exact],
                                porter=[rows[i]["ref"] for i in porter])
    else:
        mode, hits = "all", range(len(rows))
        report["search"] = {}
    report["search"].update(eligible=len(rows), selected=mode,
                            review=dict(Counter(rows[i]["status"] for i in hits)))
    signals, conversations, measurements, representatives = {}, {}, {}, {}
    for i in hits:
        r = rows[i]
        if r["status"] == "discussion":
            conversations.setdefault(r["room"], r)
        if r["status"] != "open":
            continue
        source = dict(url=r["url"], published=r["day"].isoformat(), claim=r["text"])
        if r["platform"] == "google":
            source.update(published="unknown", claim=f'Google review updated {r["day"]}. {r["text"]}')
        spec["sources"].append(source)
        sid = "S"+str(len(spec["sources"]))
        report["origins"][sid] = r["ref"]
        signals.setdefault(r["room"], sid)
        # Keep links found outside the search window, including exact reposts.
        voice = representatives.setdefault(groups.find(r["voice"]), sid)
        measurements[sid] = dict(voice=voice, origin=r["origin"], theme=_text(r.get("theme"), 80))
    if measurements:
        need(len(measurements) <= 60, "Narrow the search to sixty open matches or fewer.")
        spec["jobs"].append(dict(operator="listening", question="Which unmet needs recur independently?",
                                 data=dict(source_ids=list(measurements), measurements=measurements)))
    for index, room in enumerate(data["rooms"], 1):
        platform, placement = room["platform"], room.get("placement")
        if platform == "google":
            report["rooms"].append(dict(room=index, platform=platform, status="Listening only."))
            continue
        outcome = dict(room=index, platform=platform, status="No reviewed match or placement request.")
        report["rooms"].append(outcome)
        if placement is None:
            continue
        need(isinstance(placement, dict) and set(placement) <= {"eligible", "promotion", "links",
             "checked_on", "rules", "disclosure", "flair", "prior_status", "intent", "participation"},
             "Check placement fields.")
        discussion = placement.get("intent") == "discussion"
        example = conversations.get(index) if discussion else None
        if not example and index not in signals:
            continue
        rule = placement.get("rules")
        if not rule:
            outcome["status"] = "No rule evidence."
            continue
        need(isinstance(rule, dict) and set(rule) == {"url", "published", "claim"}, "Check the room rule.")
        _day(rule["published"])
        _text(rule["claim"])
        need(groups.find(_page_id(rule["url"])) not in denied,
             "Supply separate public rules without excluded pages.")
        server = _server(rule["url"])
        if server:
            need(platform == "discord" and all(_server(r["url"]) in (None, server)
                 for r in rows if r["room"] == index), "Check that the rules match the Discord server.")
        for field in ("disclosure", "flair"):
            if field in placement:
                _text(placement[field], 110)
        if example:
            spec["sources"].append(dict(url=example["url"], published=example["day"].isoformat(),
                                        claim=example["text"]))
            signals[index] = "S"+str(len(spec["sources"]))
        spec["sources"].append(rule)
        request = dict(placement, rules="S"+str(len(spec["sources"])), signal=signals[index], venue=room["venue"])
        if "channel" in room:
            request["channel"] = room["channel"]
        if placement.get("links") is True:
            request["destination"] = data.get("destination")
        question = ("How can we contribute to this conversation?" if discussion else
                    "Draft an original maker demonstration for review.")
        job = dict(operator=platform, data=request, question=question)
        result = _screen(spec, job, data["as_of"])
        if result:
            spec["sources"].pop()
            if example:
                spec["sources"].pop()
            outcome["status"] = result["work"]
        else:
            if example:
                report["origins"][request["signal"]] = example["ref"]
            report["origins"][request["rules"]] = f"R{index}.rules"
            spec["jobs"].append(job)
            outcome.update(status="Awaiting draft and review.", signal=request["signal"])


def _social(data, today, posts, denied, groups, spec, report):
    observations, held = [], Counter()
    for i, post in enumerate(posts, 1):
        if groups.find(post["account"]) in denied:
            held["excluded"] += 1
            continue
        published = _day(post.get("published"))
        age = post.get("age_hours")
        if post.get("paid") is not False or not post.get("asset_id"):
            held["unverified organic or missing media ID"] += 1
            continue
        need(type(age) is int and age > 0 and type(post.get("views")) is int,
             "Supply observed views and a positive age in hours.")
        if (today-published).days < age//24:
            held["future"] += 1
            continue
        item = {k:v for k, v in post.items() if k not in ("url", "published")}
        for field in ("surface", "format", "platform", "asset_id"):
            _text(item.get(field), 90)
        claim = (f'{item["platform"]} {item["surface"]}, {item["format"]}, organic. '
                 f'{post["views"]} {item.get("metric", "views")} at {age} hours.')
        spec["sources"].append(dict(url=_page(post.get("url")), published=post["published"], claim=claim))
        item["source_id"] = "S"+str(len(spec["sources"]))
        report["origins"][item["source_id"]] = f"P{i}"
        observations.append(item)
    report["held_snapshots"] = dict(held)
    if not observations:
        return
    top = max(observations, key=lambda p: p["views"])
    report["most_views"] = {k:top[k] for k in ("source_id", "format", "views")}
    trial = {k:data[k] for k in ("first_use", "destination") if k in data}
    job = dict(operator="patterns", question="Which organic format repeats?", data=dict(posts=observations, **trial))
    result = report["patterns"] = _screen(spec, job, data["as_of"])
    if result["challenge"]:
        return
    spec["jobs"].append(job)
    if "owned_platform" in data and data.get("owned_intent") != "native":
        platform = _text(data["owned_platform"], 90)
        need(all(p["platform"] == platform for p in observations), "Match the owned placement to the snapshots.")
        spec["jobs"].append(dict(operator="social", after=len(spec["jobs"]),
                                 question="Draft the proposed format for our owned placement.",
                                 data=dict(platform=platform, destination=trial["destination"])))


def run(data):
    need(isinstance(data, dict) and data.get("approved") is True and isinstance(data.get("exclude"), list)
         and data.keys() <= {"goal", "approved", "exclude", "as_of", "query", "search", "rooms", "snapshots",
                             "max_age_days", "destination", "first_use", "owned_platform", "owned_intent"}
         and data.get("owned_intent", "trial") in ("trial", "native"),
         "Supply approved redacted public material and an explicit exclusion list.")
    today = _day(data.get("as_of"))
    rooms, posts = data.get("rooms", []), data.get("snapshots", [])
    need(isinstance(rooms, list) and len(rooms) <= 9 and isinstance(posts, list) and len(posts) <= 60
         and (rooms or posts), "Supply up to nine rooms and sixty snapshots.")
    public_text(data)
    spec = dict(goal=_text(data.get("goal"), 1000), jobs=[], sources=[])
    report = dict(as_of=data["as_of"], origins={}, rooms=[])
    groups = fog.UnionFind()
    if "first_use" in data:
        _text(data["first_use"], 160)
    rows, excluded = _read(rooms, groups)
    excluded.update(_key(v, "v") for v in data["exclude"])
    for post in posts:
        need(isinstance(post, dict) and set(post) <= {"url", "published", "age_hours", "views", "format",
             "platform", "account", "surface", "metric", "asset_id", "paid", "opted_out"}
             and type(post.get("opted_out", False)) is bool, "Check the snapshot fields.")
        account = _key(post.get("account"), "v")
        groups.union(account, _page_id(post.get("url")))
        if post.get("asset_id"):
            groups.union(account, "asset/"+fog.norm_text(_text(post["asset_id"], 90)))
        if post.get("opted_out"):
            excluded.add(account)
    denied = {groups.find(v) for v in excluded}
    if "destination" in data:
        need(groups.find(_page_id(data["destination"])) not in denied, "Supply an eligible destination.")
    if rooms:
        _conversations(data, today, rows, denied, groups, spec, report)
    if posts:
        _social(data, today, posts, denied, groups, spec, report)
    if data.get("owned_intent") == "native":
        spec["jobs"].append(dict(operator="social", question="What original post would serve this audience?",
                                 data=dict(platform=_text(data.get("owned_platform"), 90), intent="native")))
    if spec["jobs"]:
        prepared = work.prepare(spec)
        if spec["jobs"][0]["operator"] == "listening":
            measures = spec["jobs"][0]["data"]["measurements"]
            report["listening"] = observations.calculate("listening", measures, prepared["sources"], {})
    return dict(report=report, brief=spec if spec["jobs"] else None)


def demo():
    day = "2026-12-14"

    def room(platform, venue, rule, entries):
        children, messages, review = [], [], {}
        for n, (voice, origin, status, text) in enumerate(entries, 1):
            key = str(n)
            if platform == "reddit":
                children.append(dict(data=dict(id=key, title=text, selftext="", created_utc=1797120000)))
            else:
                messages.append(dict(id=key, content=text, timestamp="2026-12-13T10:14:00Z"))
            review[key] = dict(url=f"https://rooms.example/{platform}/{key}", status=status,
                               voice=voice, origin=origin)
            if status == "open":
                review[key]["theme"] = "fold lines"
        rules = dict(url=f"https://rooms.example/{platform}/rules", published=day, claim=rule)
        placement = dict(eligible=True, links=platform == "reddit", promotion=True,
                         disclosure="I built PocketFold", rules=rules, checked_on=day)
        export = dict(data=dict(children=children)) if children else dict(messages=messages)
        return dict(platform=platform, venue=venue, export=export, review=review, placement=placement)

    reddit = room("reddit", "r/FictionalMapClub", "Disclosed makers may post a lesson with one link.", [
        ("v1", "o1", "open", "How do I fold a trail map so the legend stays outside?"),
        ("v2", "o2", "context", "Fold map problem solved. I rolled it instead."),
        ("v3", "o3", "open", "Will folding the park maps hide the key?"),
        ("v4", "o4", "open", "Which fold keeps my paper map dry?"),
    ])
    discord = room("discord", "Model Trail Club", "Disclosed maker exercises in #showcase only. No links.", [
        ("v5", "o5", "open", "I need a fold map for an accordion booklet."),
        ("v6", "o1", "open", "How do I fold a trail map so the legend stays outside?"),
        ("v7", "o7", "context", "This map shows folded rock strata."),
        ("v8", "o8", "open", "Can maps be creased without tearing?"),
    ])
    discord["channel"] = "#showcase"
    snapshots = [dict(url=f"https://clips.example/{i}", published="2026-12-10", platform="YouTube Shorts",
                      account="v9", surface="short", age_hours=48, format=label, views=views,
                      paid=False, asset_id=f"a{i}") for i, (label, views) in enumerate([
                          ("plain", 50), ("plain", 70), ("plain", 65), ("plain", 60),
                          ("story", 800), ("unfold first", 165), ("unfold first", 154),
                      ], 1)]
    return dict(goal="Fictional rehearsal. PocketFold draws a folding guide when a hiker picks a map size.",
                approved=True, exclude=["v4"], as_of=day, query="fold map", search="porter",
                rooms=[reddit, discord], snapshots=snapshots, first_use="draw a first guide",
                destination="https://pocketfold.example/try", owned_platform="YouTube Shorts")
