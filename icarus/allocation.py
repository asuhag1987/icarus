"""Reserve and reassign resources for one ranked, simulated execution round."""
from collections import deque
from copy import deepcopy
from fractions import Fraction

from .evidence import Stop, need, nonempty, public_text


def _amounts(value):
    need(isinstance(value, dict) and value.keys() == {"cash", "minutes"},
         "Specify both cash and minutes.")
    cash, minutes = value["cash"], value["minutes"]
    need(type(cash) in (int, float) and 0 <= cash <= 10_000_000 and
         type(minutes) is int and 0 <= minutes <= 10_000_000,
         "Use nonnegative cash and whole minutes within the planning limits.")
    return {"cash": Fraction(str(cash)), "minutes": minutes}


def _numbers(amounts):
    cash = float(amounts["cash"])
    need(Fraction(str(cash)) == amounts["cash"], "Cash precision exceeds the report format.")
    return {"cash": cash, "minutes": amounts["minutes"]}


def _identifier(value):
    need(nonempty(value) and value.isprintable() and value == value.strip(),
         "Expected a nonempty job or receipt ID.")
    return public_text(value)


def allocate(jobs, limits, execute):
    """Run each eligible job at most once. Input order defines priority.

    Only confirmed outcomes free unspent capacity. An unknown outcome locks
    the original reservation in full until reconciled outside this round.
    """
    need(isinstance(jobs, (list, tuple)) and callable(execute), "Expected ranked jobs and an executor.")
    remaining = _amounts(limits)
    spent = _amounts({"cash": 0, "minutes": 0})
    reserved = spent.copy()
    waiting, queue, events = {}, deque(), []
    identifiers, receipts = set(), set()

    # Validate the entire plan before the first simulated action.
    for job in jobs:
        need(isinstance(job, dict) and nonempty(job.get("title")) and nonempty(job.get("status")),
             "Each job needs a title and status.")
        key = _identifier(job.get("id"))
        need(key not in identifiers, "Duplicate job ID.")
        identifiers.add(key)
        cost = _amounts({k: job.get(k) for k in remaining})
        if job["status"] == "Rehearsed" and nonempty(job.get("proof")):
            waiting[key] = (job, cost)

    def reserve(source=None):
        for key, (job, cost) in list(waiting.items()):
            if any(cost[k] > remaining[k] for k in remaining):
                continue
            before = _numbers(remaining)
            for k in remaining:
                remaining[k] -= cost[k]
                reserved[k] += cost[k]
            del waiting[key]
            queue.append((key, job, cost))
            events.append(dict(action="reassign" if source else "reserve", job=key,
                               before=before, after=_numbers(remaining), allocation=_numbers(cost),
                               reason=(f"Capacity released by {source} now covers this job."
                                       if source else "Ranked job fits both limits.")))

    reserve()
    while queue:
        key, job, cost = queue.popleft()
        try:
            result = execute(deepcopy(job))
        except Exception:
            raise Stop("Execution failed. Reconcile the reservation before retrying.") from None
        need(isinstance(result, dict) and result.get("status") in ("accepted", "blocked", "unknown"),
             "Expected a confirmed or unknown execution result.")
        receipt = _identifier(result.get("receipt"))
        need(receipt not in receipts, "Duplicate execution receipt.")
        receipts.add(receipt)
        actual = _amounts(result.get("actual"))
        need(all(actual[k] <= cost[k] for k in cost), "Actual use exceeds the reservation.")
        status = result["status"]
        before = _numbers(remaining)
        if status == "unknown":
            reason = "Unconfirmed execution. Keep the full reservation until reconciled."
            action = "hold"
        else:
            for k in remaining:
                reserved[k] -= cost[k]
                spent[k] += actual[k]
                remaining[k] += cost[k] - actual[k]
            reason = f"{status.capitalize()}. Charge actual use and release any unused capacity."
            action = "settle"
        events.append(dict(action=action, job=key, before=before, after=_numbers(remaining),
                           status=status, actual=_numbers(actual), receipt=receipt, reason=reason))
        if before != events[-1]["after"]:
            reserve(key)

    return dict(events=events, remaining=_numbers(remaining), spent=_numbers(spent),
                reserved=_numbers(reserved), waiting=list(waiting))
