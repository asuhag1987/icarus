"""Let blinded draft quality determine eligibility for a separate acquisition rehearsal."""
import re

from .. import contest, learning
from ..evidence import digest, need


def screen(batch):
    """Only pass exact method IDs and verdicts forward, never the briefs or grading keys."""
    frozen = learning.freeze(batch)
    need(batch["trials"].keys() <= learning.menu().keys(),
         "Use separate Reddit and Discord trials for the community specialist.")
    decisions = {}
    for track, row in batch["trials"].items():
        versions = row["versions"]
        guide_ids = [v for m, v in versions.items() if m != learning.PLAIN]
        need(len(set(guide_ids)) == len(guide_ids) and
             all(re.fullmatch("[a-f0-9]{64}", h) for h in guide_ids),
             "Use a distinct SHA-256 for each compared reference.")
        report = contest.select(row["ballots"])
        leader = report["recommendation"]
        decisions[track] = dict(
            model=batch["model"], trial=digest(row), cases=frozen["plans"][track]["cases"],
            preferred=versions[leader] if leader and leader != learning.PLAIN else None,
            unaided_won=leader == learning.PLAIN,
            plain_eligible=report["eligible"][learning.PLAIN],
            tested=guide_ids,
            excluded=[versions[k] for k, ok in report["eligible"].items()
                      if k != learning.PLAIN and not ok])
    return decisions


def merge(previous, batch):
    if batch is None:
        return previous.copy()
    current = previous.copy()
    decisions = screen(batch)
    need(all(prior["model"] == batch["model"] for prior in previous.values()),
         "Create a new study for a different writing model.")
    for track, decision in decisions.items():
        prior = previous.get(track, {})
        applied = prior.get("applied", [prior["trial"]] if prior else [])
        if decision["trial"] in applied:
            continue
        decision["applied"] = applied + [decision["trial"]]
        # A new result for another document cannot clear an earlier rejection.
        decision["excluded"] = sorted(set(prior.get("excluded", [])) - set(decision["tested"])
                                      | set(decision["excluded"]))
        current[track] = decision
    return current
