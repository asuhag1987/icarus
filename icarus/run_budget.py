"""Reconstruct remaining experiment budgets from a reviewed plan and its events."""
from .commitments import _amount, _cents, _usd
from .evidence import need, nonempty


def _cost(rows, experiment, cash, minutes):
    need(nonempty(experiment) and experiment in rows, "Choose an experiment in the reviewed plan.")
    row = rows[experiment]
    need(type(minutes) is int and 0 <= minutes <= row["minutes"],
         "Check remaining whole minutes for this experiment.")
    amount = _cents(cash)
    initial = _cents(row["initial"])
    conditional = _cents(row["conditional"])
    need(amount <= initial + conditional, "This cost exceeds the remaining experiment budget.")
    return amount, initial, conditional


def balances(plan, limits, events):
    """Replay settled and outstanding costs. Both consume the experiment's capacity.

    The plan has already passed commitments.totals. The caller supplies the current
    disposition of each charge once. Only time allocated to experiments is usable.
    """
    rows = {item["name"]: dict(initial=item["first_usd"], conditional=item["later_usd"],
                                minutes=int(_amount(item["hours"]) * 60))
            for item in plan["experiments"]}
    totals = dict(spent=0, held=0)
    for event in events:
        need(isinstance(event, dict) and event.get("status") in ("held", "spent"),
             "Classify each charge as spent or held.")
        name, minutes = event.get("experiment"), event.get("minutes")
        cost, initial, conditional = _cost(rows, name, event.get("cash"), minutes)
        totals[event["status"]] += cost
        rows[name] = dict(initial=_usd(max(0, initial - cost)),
                          conditional=_usd(conditional - max(0, cost - initial)),
                          minutes=rows[name]["minutes"] - minutes)
    return dict(ceiling=limits["cash"], spent=_usd(totals["spent"]), held=_usd(totals["held"]),
                minutes=sum(row["minutes"] for row in rows.values()), by_experiment=rows)


def check(balances, experiment, cash, minutes, release, observed):
    """Validate a proposal without reserving funds. A reviewer checks the release rationale."""
    amount, initial, _ = _cost(balances["by_experiment"], experiment, cash, minutes)
    if amount > initial:
        need(observed is True and nonempty(release),
             "Conditional funds require an observed result and an explanation of the release.")
