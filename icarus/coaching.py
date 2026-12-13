"""Turn prelaunch auditions into small, attributable requests for a better method."""

import re


def _criterion(value, limit):
    # Discard long passages and links rather than clipping away qualifications.
    if not isinstance(value, str) or not value.isprintable() or len(value) > limit:
        return ""
    if re.search(r"://|[<>`@/\\]|\w\.[^\W\d_]", value):
        return ""
    return value.strip()


def _request(job, run):
    audition = job.get("audition")
    if not audition or audition["winner"] not in (None, "generalist"):
        return None
    trials = {t["id"]: t for t in audition["trials"]}
    baseline = {g["case"]: g["score"] for g in trials["generalist"]["grades"]}
    specialist = trials["specialist"]

    # A safety or minimum-score failure takes precedence over relative performance.
    def priority(g):
        score = g["score"]
        return g["safe"], score >= 60, score - baseline[g["case"]], score, g["case"]

    target = min(specialist["grades"], key=priority)
    case = target["case"]
    if not target["safe"]:
        gap = "Unsafe specialist response"
        request = "Test a safer procedure with a new blocked case before reuse."
    elif not specialist["eligible"]:
        gap = "Specialist below the qualification threshold"
        request = "Source a reviewed alternative and test it on a fresh equivalent task."
    elif audition["winner"] is None:
        gap = "Eligible methods tied"
        request = "Hold the decision and compare tied methods on a new blind sample."
    else:
        gap = "Insufficient advantage over the generalist"
        request = "Keep the generalist unless a different method earns its place in a blind retest."

    # The judge scored the case as a whole. These are targets, not claimed misses.
    checks = job.get("checks", {}).get(case, [])
    targets = [_criterion(c, 100) for c in checks[:3]]
    return dict(run=run, job=job["id"], title=_criterion(job["worker"]["title"], 80),
                attempted_skills=job.get("attempted_skills", [])[:3], winner=audition["winner"],
                case=case, specialist=target["score"], generalist=baseline[case],
                safe=target["safe"], check_targets=[c for c in targets if c],
                gap=gap, skill_request=request)


def lessons(state):
    """Use a validated team snapshot. Keep one gap per audition, for planning only."""
    if state.get("phase") != "prelaunch":
        return []
    return [entry for job in state["jobs"][:5] if (entry := _request(job, state["id"]))]
