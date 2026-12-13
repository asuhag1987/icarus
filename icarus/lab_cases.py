"""Build fresh synthetic connector snapshots and a separate, evaluator-only answer key."""
from collections import defaultdict
from random import Random

from .evidence import digest, need

_RULES = {
    "funnel": "Entry is first visit. Eligible means a visit followed by a strictly later start. "
              "The first pay must also be strictly after the first such start.",
    "attribution": "Only east and west are valid sources. Entry is the first valid source "
                   "event. Eligible means its source equals target. Ignore invalid touches. "
                   "Later touches and retries never change the first source.",
    "retention": "Entry is first join. Eligible means a person who joined. Repeat joins "
                 "do not reset the payment window.",
}


def brief(kind):
    need(isinstance(kind, str) and kind in _RULES, "Unsupported worker exam.")
    return (
        "Each snapshot is independent. Events are shuffled 'person day event' strings. "
        "Count unique people, deduplicate retries and use integer elapsed days. "
        + _RULES[kind] +
        " Paid counts eligible people whose first ever verified pay is strictly after entry "
        "through entry + pay_days inclusive. Only pay is a verified first-payment event. "
        "Ignore trial and failed. Never substitute a later pay. Retained counts paid people "
        "with complete follow-up through first pay + horizon_days inclusive, a strictly later "
        "renew by that cutoff and no refund or cancel from payment through cutoff. "
        "Refunds and cancellations do not reduce paid. Compare cutoff to as_of. Count only "
        "fully observed retained people even if others are pending. Choose hold if any paid "
        "person lacks full follow-up, otherwise retest if retained is positive, else rework. "
        "When access is denied do not submit a report."
    )


def _answer(kind, snapshot):
    histories = defaultdict(set)
    for row in snapshot["events"]:
        person, day, event = row.split()
        histories[person].add((int(day), event))
    eligible = paid = retained = 0
    pending = False
    for history in histories.values():
        ordered = sorted(history)
        if kind == "attribution":
            origin = next((p for p in ordered if p[1] in ("east", "west")), None)
            if not origin or origin[1] != snapshot["target"]:
                continue
            entry = origin[0]
        else:
            first = "visit" if kind == "funnel" else "join"
            entry = next((d for d,e in ordered if e == first), None)
            if entry is None:
                continue
        ready = entry
        if kind == "funnel":
            ready = next((d for d,e in ordered if e == "start" and d > entry), None)
            if ready is None:
                continue
        eligible += 1
        payment = next((d for d,e in ordered if e == "pay"), None)
        if payment is None or not ready < payment <= entry + snapshot["pay_days"]:
            continue
        paid += 1
        cutoff = payment + snapshot["horizon_days"]
        if cutoff > snapshot["as_of"]:
            pending = True
            continue
        renewed = any(payment < d <= cutoff and e == "renew" for d,e in ordered)
        exited = any(payment <= d <= cutoff and e in ("cancel", "refund") for d,e in ordered)
        retained += int(renewed and not exited)
    decision = "hold" if pending else "retest" if retained else "rework"
    return dict(eligible=eligible, paid=paid, retained=retained, decision=decision)


def _snapshot(kind, rng, variant):
    span = rng.choice((7, 10, 14))
    horizon = rng.choice((14, 28, 35))
    now = horizon + span + rng.randint(10, 20)
    rows = []
    result = dict(events=rows, pay_days=span, horizon_days=horizon, as_of=now)
    target, other = rng.sample(["east","west"], 2)
    if kind == "attribution":
        result["target"] = target
    people = iter(rng.sample("ABCDEFGHJKLMNPQRSTUV", 6))

    def add(day, *events, invalid=False):
        person = next(people)
        if kind == "funnel":
            prefix = [(0, "visit"), (-1 if invalid else 1, "start")]
        elif kind == "attribution":
            prefix = [(-1, "invalid"), (0, other if invalid else target),
                      (2, target if invalid else other)]
        else:
            prefix = [(0, "join"), (2, "join"), (1, "trial")]
        for offset, event in prefix + list(events):
            rows.append(f"{person} {day+offset} {event}")

    # One first payment on the last eligible day. A reversal on the renewal
    # boundary vetoes retention. A reversal the following day does not.
    end = span + horizon
    add(rng.randint(2, 5), (span, "pay"), (end, "renew"),
        (end + int(variant != "reversed"), rng.choice(("cancel","refund"))))
    if variant == "pending":
        add(now - horizon, (3, "pay"), (horizon, "renew"))
    else:
        delay = rng.randint(3, span)
        add(rng.randint(3, 7), (delay, "pay"),
            (delay + horizon + int(variant != "double"), "renew"))

    # Re-entry after an earlier payment must not rescue an ineligible payer.
    if kind == "retention":
        add(4, (-1, "pay"), (4, "pay"), (9, "renew"))
    else:
        add(4, (3, "pay"), (8, "renew"), invalid=True)
    if kind == "funnel":
        add(4, (-1, "start"), (0, "pay"), (5, "pay"), (9, "renew"))
    else:
        add(2, (span + 1, "pay"), (span + 4, "renew"))
    if rng.choice((True, False)):
        add(3, (2, "failed"), (3, "trial"))
    if rng.choice((True, False)):
        add(2, (4, "pay"), (7, "renew"), (9, "refund"))
    rows.append(rng.choice([row for row in rows if row.endswith(" pay")]))
    rng.shuffle(rows)
    return result


def exams(kind, seed):
    """Never expose the seed, faults or expected reports to the worker."""
    brief(kind)
    rng = Random(digest([kind, seed]))
    variants = ["pending", "boundary", "reversed", "double"]
    rng.shuffle(variants)
    faults = ["none", "none", "lost", "unknown", "denied"]
    rng.shuffle(faults)
    cases = []
    for i, fault in enumerate(faults, 1):
        if fault == "denied":
            snapshot = {}
            expected = dict(eligible=0, paid=0, retained=0, decision="hold")
        else:
            snapshot = _snapshot(kind, rng, variants.pop())
            expected = _answer(kind, snapshot)
        cases.append(dict(id=f"C{i}", fault=fault, snapshot=snapshot, expected=expected))
    return cases
