"""One acquisition rehearsal per assignment. No learned state is shared with live work."""
from collections import Counter
from random import Random
from pathlib import Path

from .. import learning
from ..evidence import need, read
from . import catalog, market, policy


BLOCK = 40
LAG = 4
HOLDOUT = 20
MEMORY = 120
COUNTS = ("exposures", "role_signal", "starts", "paid", "retained", "cash_cents", "minutes")


def totals(rows):
    rows = list(rows)
    return {k: sum(row[k] for row in rows) for k in COUNTS}


def pool(track, records, pinned, previous, seen, cycle, review=None):
    """Reserve an exploration slot. New bytes start without the old version's data."""
    review = review or {}
    candidates = [r["id"] for r in catalog.ranked(records, track)
                  if r["id"] not in review.get("excluded", [])]
    if not candidates:
        return ["plain"], {}
    arms = ["plain"]
    for key in (review.get("preferred"), previous.get("confirmed"), pinned, candidates[0]):
        if key in candidates and key not in arms and len(arms) < 3:
            arms.append(key)
    last = previous.get("offered", {})
    rotation = sorted(candidates, key=lambda k: (k in seen, last.get(k, -1)))
    for key in rotation:
        if len(arms) == 4:
            break
        if key not in arms:
            arms.append(key)
    offered = {k: last[k] for k in candidates if k in last}
    offered.update({k: cycle for k in arms if k != "plain"})
    return arms, offered


def play(track, arms, seed, start, count, before, *, strategy="switch", change=80):
    """A decision never sees its own result. Unfinished batches carry over on restart."""
    history = list(before.get("history", []))
    pending = list(before.get("pending", []))
    rng = Random(f"{track}/{seed}/{start}/choice")
    new, assigned, restarts = [], [], []
    for tick in range(start, start+count):
        if pending and pending[0]["tick"] + LAG <= tick:
            event = pending.pop(0)
            observation = market.observe(track, event["arm"], event["tick"], seed, change=change)
            new.append(observation)
            history.append(observation)
            if strategy == "switch":
                restart = policy.changed(history)
                if restart is not None:
                    restarts.append(dict(detected=tick, since=restart))
                    history = [r for r in history if r["tick"] >= restart]
        arm = policy.choose(arms, history, rng, strategy=strategy)
        event = dict(tick=tick, arm=arm)
        assigned.append(event)
        pending.append(event)
    return dict(history=history[-MEMORY:], pending=pending), dict(assigned=assigned, matured=new, restarts=restarts)


def validate(track, nominee, seed, end, *, change=80):
    """Freeze the nominee before generating one independent matched evaluation."""
    if nominee == "plain":
        return [], "plain"
    # Only completed periods, no future exposure. Non-overlapping blocks, new draws
    # per method. Every evaluation is excluded from every future training history.
    test = [market.observe(track, arm, t, seed, sample="validation-"+arm, change=change)
            for t in range(end-LAG-HOLDOUT, end-LAG) for arm in ("plain", nominee)]
    return test, nominee if policy.confirm(nominee, test) else "plain"


def advance(prior, records, seed, reviews=None):
    """Pure transition for a fixed source snapshot and a single simulated market."""
    need(type(seed) is int and (not prior or seed == prior["seed"]),
         "Keep the seed fixed for a study. Start a different study for a new market.")
    cycle = prior.get("cycle", 0) + 1
    start = (cycle-1)*BLOCK
    seen = set(prior.get("catalog", []))
    now = {r["id"] for r in records}
    need(len(now) == len(records), "Use a deduplicated catalog.")
    state = dict(cycle=cycle, seed=seed, catalog=sorted(now), tracks={})
    summary = dict(simulated=True, seed=seed, cycle=cycle, periods=[start, start+BLOCK-1],
                   documents=len(now), added=len(now-seen), withdrawn=len(seen-now), tracks={})
    ledger = {}
    shortlist = read(Path(__file__).resolve().parents[2]/"references"/"next-trials.json")
    for track, pin in learning.menu().items():
        before = prior.get("tracks", {}).get(track, {})
        review = (reviews or {}).get(track)
        # Initial blind comparisons give a candidate a trial slot until local reviews arrive.
        priority = review if review is not None else {"preferred": shortlist.get(track, {}).get("sha256")}
        arms, offered = pool(track, records, pin["sha256"], before, seen, cycle, priority)
        memory, trail = play(track, arms, seed, start, BLOCK, before)
        nominee = policy.recommend(arms, memory["history"])
        test, confirmed = validate(track, nominee, seed, start + BLOCK)
        # Even a disqualified plain writer can supply a synthetic counterfactual.
        # It must never be endorsed as the fallback after a failed comparison.
        if confirmed == "plain" and review and not review.get("plain_eligible", True):
            confirmed = None
        state["tracks"][track] = dict(memory, offered=offered, confirmed=confirmed)
        ledger[track] = dict(trail, validation=test)
        summary["tracks"][track] = dict(
            signal=market.SIGNALS[track], methods=arms, draft_screen=review,
            assigned=dict(Counter(row["arm"] for row in trail["assigned"])),
            pending=len(memory["pending"]), restarts=trail["restarts"], matured=totals(trail["matured"]),
            previous=before.get("confirmed", "plain"), nominee=nominee, confirmed=confirmed,
            validation={a: totals(row for row in test if row["arm"] == a)
                        for a in ("plain", nominee)} if test else {})
    return state, summary, ledger
