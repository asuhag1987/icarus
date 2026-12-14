"""Work out what the supplied observations establish before sending a writing job."""
from collections import Counter, defaultdict
from .evidence import need, nonempty
from .commitments import _cents


def _listening(rows):
    from .operators._fog import UnionFind
    groups = UnionFind()
    themes = defaultdict(list)
    for sid, row in rows.items():
        need(isinstance(row,dict) and set(row) == {"voice","origin","theme"}
             and all(nonempty(x) and x.isprintable() and len(x) <= 80
                     and x.strip().casefold() not in ("unknown","none","n/a") for x in row.values()),
             "Use a reviewed theme and opaque voice and origin IDs for each item.")
        theme, voice, origin = (row[k].strip().casefold() for k in ("theme","voice","origin"))
        groups.union("voice/"+voice,"origin/"+origin)
        themes[theme].append((sid, "voice/"+voice))
    lines = []
    for theme, group in sorted(themes.items()):
        independent = len({groups.find(v) for _,v in group})
        refs = ", ".join(sorted(k for k,_ in group))
        lines.append(f"{theme} — {independent} distinct evidence groups in {len(group)} items ({refs}).")
    return lines


def _count(n):
    need(type(n) is int and 0 <= n <= 10**12, "Use nonnegative whole audience counts.")
    return n


def _creators(rows, brief):
    from .operators.creators import _estimate
    result = []
    for sid, row in rows.items():
        need(isinstance(row,dict) and set(row) <= {"views","followers","distribution","quote_usd","fee_separate"}
             and type(row.get("fee_separate", False)) is bool
             and not (row.get("fee_separate") and row.get("quote_usd") is not None)
             and isinstance(row.get("views"),list) and 1 <= len(row["views"]) <= 100
             and type(row.get("distribution")) in (bool,type(None)), "Check the creator sample and deal.")
        for n in row["views"]:
            _count(n)
        followers = _count(row.get("followers",0))
        quote, cap = row.get("quote_usd"), brief["remaining"]["cash"]
        if quote is not None:
            _cents(quote)
        stats = _estimate(row)
        typical = stats["median_views"]
        placement = {True:"placement",False:"production only",None:"distribution unknown"}[row.get("distribution")]
        facts = [sid, placement, f"median {typical} views over {len(row['views'])} posts"]
        if followers:
            facts.append(f"{typical/followers:.2f} times followers")
        if len(row["views"]) == 1:
            facts.append("single observation")
        if quote is None:
            facts.append("fee reviewed separately" if row.get("fee_separate") else "fee unknown")
        elif cap is not None and _cents(quote) > _cents(cap):
            facts.append("over budget")
        elif stats["scenario_usd_per_1k"] is not None:
            facts.append("USD "+stats["scenario_usd_per_1k"]+" per thousand historical views")
        result.append(" · ".join(facts))
    return result


def calculate(role, rows, sources, brief):
    ids = {s["id"] for s in sources}
    need(isinstance(rows,dict) and 0 < len(rows) <= 60 and set(rows) <= ids,
         "Use a nonempty measurement map keyed by visible source IDs.")
    if role == "listening":
        return _listening(rows)
    if role == "creator_scout":
        return _creators(rows,brief)
    if role == "ai_search":
        # Code reviewed answers separately from citation support. Omission is not an error.
        answer, citation = Counter(), Counter()
        for row in rows.values():
            need(isinstance(row,dict) and set(row) == {"claim","citation"}
                 and row["claim"] in ("accurate","wrong","omitted","unknown")
                 and row["citation"] in ("supports","unrelated","absent","unknown"),
                 "Classify each reviewed answer and its citation separately.")
            answer[row["claim"]] += 1
            citation[row["citation"]] += 1
        return [f"Reviewed sample of {len(rows)}. No population estimate.",
                "Answer · " + ", ".join(f"{k} {answer[k]}" for k in sorted(answer)),
                "Citation · " + ", ".join(f"{k} {citation[k]}" for k in sorted(citation))]
    if role == "partnerships":
        result = []
        for sid, row in rows.items():
            need(isinstance(row,dict) and set(row) == {"members","matched","existing"},
                 "Give a population, matched subset and known overlap for each partner.")
            total, matched, existing = (_count(row[k]) for k in ("members","matched","existing"))
            need(existing <= matched <= total, "Reconcile partner counts and known overlap.")
            result.append(f"{sid} · possible non-users {matched-existing} to {total-existing} "
                          f"of {total}, including {total-matched} unmatched. Exposure unknown.")
        return result
    need(False, "No measurement format for this job.")
