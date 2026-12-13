"""Approved local specialists. Jobs carry data, never code or tool permissions."""
from copy import deepcopy

from ..evidence import need, nonempty, public_text, validate_sources
from ..model import TEXT, array, record, validate
from . import community, creators, paid, social

TEAM = {m.ID: m for m in (community, creators, paid, social)}
RESULT = record(finding=TEXT, work=TEXT, challenge={"type":"boolean"},
                source_ids=array(TEXT), artifacts=array(record(title=TEXT, body=TEXT)))


def catalog():
    return {key:dict(job=m.DESCRIPTION, origins=list(m.SOURCES)) for key,m in TEAM.items()}


def inputs(data):
    need(isinstance(data, dict) and set(data) <= set(TEAM)
         and all(isinstance(d, dict) for d in data.values()),
         "Use a map of registered operator IDs to private input objects.")
    return public_text(data)


def protect(sources, assignments):
    """Remove opted-out evidence before any model sees it. Keep stable row numbers."""
    from ..director import _page
    blocked, posts, excluded, candidates = set(), [], [], []
    ids = validate_sources(sources)
    need(len({_page(s) for s in sources})==len(ids),
         "Use distinct source pages. Check aliases, trailing slashes and URL fragments.")
    for key, data in assignments:
        if key == "community":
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
    groups = community.fog.UnionFind()
    for post in posts:
        for identity in [post["author"], *post.get("aliases", [])]:
            groups.union(post["source"], community._identity(identity))
    for row in candidates:
        for field in ("name", "contact"):
            if field in row:
                groups.union(row["source_id"], (field+"="+row[field].strip().casefold()))
        if row.get("opted_out"):
            blocked.add(row["source_id"])
    denied = {groups.find(community._identity(x)) for x in excluded}
    denied.update(groups.find(sid) for sid in blocked)
    blocked = {sid for sid in ids if groups.find(sid) in denied}
    return [row if row["id"] not in blocked else
            dict(id=row["id"], claim="Excluded. Do not use.", market="withheld",
                 published="unknown", url="https://excluded.invalid/"+row["id"]) for row in sources]


def visible(sources):
    return [r for r in sources if r["url"] != "https://excluded.invalid/"+r["id"]]


def perform(operator, brief, data, ask):
    """Use the same implementation whether selected by the founder or the lead."""
    need(operator in TEAM and isinstance(data,dict), "Unknown operator or invalid job data.")
    module = TEAM[operator]
    validate_sources(brief["sources"])
    public_text([brief,data])
    brief, data = deepcopy(brief), deepcopy(data)
    protected = validate_sources(brief["sources"]) - validate_sources(visible(brief["sources"]))
    if operator == "community":
        for post in data.get("posts", []):
            need(post["rules"] not in protected, "Supply eligible reply rules.")
            if post["source"] in protected and "exclude" in data:
                data["exclude"].append(post["author"])
    elif operator == "creators":
        for row in data.get("candidates", []):
            if row["source_id"] in protected:
                row["opted_out"] = True
    else:
        brief["sources"] = visible(brief["sources"])
    ids = validate_sources(brief["sources"]) - protected

    def private(stage,instructions,payload,schema):
        prefix = "creator" if operator == "creators" else operator
        need(stage.startswith(prefix+"_"),
             "Specialists may request private model work only.")
        return ask(stage=stage, instructions=instructions,
                   payload=dict(payload, operator=operator, upstream=list(module.SOURCES)),
                   schema=schema)

    result = module.run(brief, data, private)
    validate(public_text(result), RESULT)
    refs = result["source_ids"]
    need(len(set(refs)) == len(refs) and set(refs) <= ids, "Unknown or repeated evidence.")
    for field,limit in (("finding",800),("work",1200)):
        need(nonempty(result[field]) and len(result[field]) <= limit, "Invalid operator summary.")
    need((result["challenge"] or result["artifacts"]) and
         all(nonempty(a["title"]) and nonempty(a["body"]) for a in result["artifacts"]),
         "Return actual work or give a specific blocker.")
    return dict(result, operator=operator, question=brief["question"], origins=list(module.SOURCES))
