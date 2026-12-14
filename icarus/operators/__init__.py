"""Approved local specialists. Jobs carry data, never code or tool permissions."""
from copy import deepcopy
from urllib.parse import unquote, urlsplit

from .. import methods
from ..evidence import need, nonempty, public_text, validate_sources
from ..model import TEXT, array, record, validate
from . import ad_research, community, creators, paid, patterns, rooms, seo, social, store_check

TEAM = {m.ID: m for m in (ad_research, community, creators, paid, patterns, seo, social, store_check)}
TEAM.update((job, methods.Desk(job)) for job in methods.ROLES)
RESULT = record(finding=TEXT, work=TEXT, challenge={"type":"boolean"},
                source_ids=array(TEXT), artifacts=array(record(title=TEXT, body=TEXT)))


def catalog(edition=2):
    jobs = {key:dict(job=m.DESCRIPTION, origins=list(m.SOURCES)) for key,m in TEAM.items()}
    if edition >= 2:
        jobs["community"]["job"] += " For original posts use reddit or discord via data.platform and verified room rules."
    return jobs


def inputs(data):
    need(isinstance(data, dict) and set(data) <= set(TEAM)
         and all(isinstance(d, dict) for d in data.values()),
         "Use a map of registered operator IDs to private input objects.")
    return public_text(data)


def _page(row):
    u=urlsplit(row["url"])
    return u.hostname,unquote(u.path).rstrip("/"),u.query


def protect(sources, assignments, goal=""):
    """Remove opted-out evidence before any model sees it. Keep stable row numbers."""
    blocked, posts, excluded, candidates = set(), [], [], []
    ids = validate_sources(sources)
    need(len({_page(s) for s in sources})==len(ids)
         and len({seo.source_key(s["url"]) for s in sources})==len(ids),
         "Use distinct source pages. Check aliases, trailing slashes and URL fragments.")
    groups = community.fog.UnionFind()
    accounts, search = {}, []
    destinations = [dict(destination=url) for url in social._urls(goal)]
    for key, data in assignments:
        if data.get("destination"):
            destinations.append(dict(destination=data["destination"]))
        if key == "search_copy" and isinstance(data.get("production"),dict):
            destinations.append(dict(destination=data["production"].get("destination")))
        if key == "seo":
            search.append(data)
        if key == "patterns":
            blocked.update(patterns.suppressed_sources(data, sources))
            for row in data.get("posts", []):
                groups.union(row["source_id"], patterns._identity(row))
                handle = community.fog.norm_text(row["account"]).lstrip("@")
                accounts.setdefault(handle, set()).add(row["source_id"])
        if key == "community" and "platform" in data:
            need(data["platform"] in ("reddit","discord") and
                 not ({"posts","exclude","max_age_days"} & data.keys()),
                 "Keep original placements and reply screening in separate assignments.")
        if key == "community" and "platform" not in data:
            blocked.update(community.suppressed_sources(data, sources))
            posts.extend(data.get("posts", []))
            excluded.extend(data.get("exclude", []))
        if key == "creators":
            rows = data.get("candidates", [])
            need(isinstance(rows, list), "Supply a list of creators.")
            for row in rows:
                creators._check(row, ids)
                candidates.append(row)
    # Link across assignments as well as within one batch.
    if search:
        blocked.update(seo.suppressed_sources(search, sources))
    for post in posts:
        for identity in [post["author"], *post.get("aliases", [])]:
            groups.union(post["source"], community._identity(identity))
    for row in candidates:
        for field in ("name", "contact"):
            if field in row:
                value = row[field].strip().casefold()
                if field == "name":
                    value = community.fog.norm_text(value).lstrip("@")
                    for sid in accounts.get(value, ()):
                        groups.union(row["source_id"], sid)
                groups.union(row["source_id"], field+"="+value)
        if row.get("opted_out"):
            blocked.add(row["source_id"])
    denied = {groups.find(community._identity(x)) for x in excluded}
    denied.update(groups.find(sid) for sid in blocked)
    blocked = {sid for sid in ids if groups.find(sid) in denied}
    if search or blocked:
        seo.suppressed_sources(search + destinations, sources, blocked)
    return [row if row["id"] not in blocked else
            dict(id=row["id"], claim="Excluded. Do not use.", market="withheld",
                 published="unknown", url="https://excluded.invalid/"+row["id"]) for row in sources]


def visible(sources):
    return [r for r in sources if r["url"] != "https://excluded.invalid/"+r["id"]]


def perform(operator, brief, data, ask, *, writer=None, edition=2):
    """Run a registered specialist on the supplied brief."""
    need(operator in TEAM and isinstance(data,dict), "Unknown operator or invalid job data.")
    module = TEAM[operator]
    if writer is None:
        writer = methods.default(operator)
    need(methods.allowed(operator, writer), "No reviewed method for this job.")
    validate_sources(brief["sources"])
    public_text([brief,data])
    brief, data = deepcopy(brief), deepcopy(data)
    protected = validate_sources(brief["sources"]) - validate_sources(visible(brief["sources"]))
    room = operator == "community" and "platform" in data and edition >= 2
    if operator == "community" and not room:
        for post in data.get("posts", []):
            need(post["rules"] not in protected, "Supply eligible reply rules.")
            if post["source"] in protected and "exclude" in data:
                data["exclude"].append(post["author"])
    elif operator == "creators":
        for row in data.get("candidates", []):
            if row["source_id"] in protected:
                row["opted_out"] = True
    elif operator != "patterns":
        brief["sources"] = visible(brief["sources"])
    ids = validate_sources(brief["sources"]) - protected

    def private(stage,instructions,payload,schema):
        prefix = "creator" if operator == "creators" else operator
        need(stage.startswith(prefix+"_"),
             "Specialists may request private model work only.")
        if operator not in methods.ROLES and not room:
            payload = dict(payload, operator=operator, upstream=list(module.SOURCES))
        return dispatch(stage=stage, instructions=instructions, payload=payload, schema=schema)

    selection = None
    origins = list(module.SOURCES)
    if operator in methods.ROLES:
        dispatch = ask
        result, selection = module.run(brief, data, private, writer, edition=edition)
        if writer == "focused":
            origins = methods.sources(operator, focused=True)
        elif writer not in ("compare", "library"):
            origins = []
    else:
        dispatch = methods.writer(ask, operator, writer)
        if room:
            need(writer == "standard", "Room drafts use the reviewed platform method.")
            result = rooms.run(brief, data, private)
            origins = list(rooms.ORIGINS[data["platform"]])
        elif operator in ("creators", "paid", "social", "seo", "store_check", "community"):
            result = module.run(brief, data, private, edition=edition)
        else:
            result = module.run(brief, data, private)
        if writer == "library":
            origins.extend(methods.sources(operator))
    validate(public_text(result), RESULT)
    refs = result["source_ids"]
    need(len(set(refs)) == len(refs) and set(refs) <= ids, "Unknown or repeated evidence.")
    for field,limit in (("finding",800),("work",1200)):
        need(nonempty(result[field]) and len(result[field]) <= limit, "Invalid operator summary.")
    need((result["challenge"] or result["artifacts"]) and
         all(nonempty(a["title"]) and nonempty(a["body"]) for a in result["artifacts"]),
         "Return actual work or give a specific blocker.")
    if room:
        result["placement"] = data["platform"]
    if selection:
        result["comparison"] = selection
    return dict(result, operator=operator, question=brief["question"], origins=origins)
