"""Measure first subscriptions from one complete, consented, tagged event export."""
from collections import defaultdict
from datetime import timedelta
import re

from .evidence import need, nonempty
from .outcomes import _FIELDS, _time


_ORDER = ("visit", "start", "subscribe", "renew", "cancel", "refund")
_COUNTS = ("arrivals", "starts", "paid", "matured", "retained", "refunds", "cancellations")


def summarize(rows, tag, as_of, *, horizon_days=30):
    """Count people, never event volume. Each visitor has one subscription episode.

    Subscribe and renew denote confirmed payments. Paid counts gross first payments.
    Matured means the full horizon from payment has elapsed. Retained requires a
    matured payment, a later confirmed renewal by that inclusive boundary, and no
    cancel or refund through it. This measures renewal evidence, not entitlement.
    Exits are counted separately through the same horizon and may overlap.
    Equal timestamps follow funnel order, with exits overriding renewals.
    """
    need(isinstance(rows, list) and nonempty(tag), "Supply a cohort and an exact job tag.")
    need(type(horizon_days) is int and 1 <= horizon_days <= 365,
         "Choose a whole observation window of 1 to 365 days.")
    now, window = _time(as_of), timedelta(days=horizon_days)
    people = defaultdict(set)
    for row in rows:
        need(isinstance(row, dict) and row.keys() == _FIELDS and all(map(nonempty, row.values())),
             "Expected job, visitor, session, at and event.")
        need(row["job"] == tag and row["event"] in _ORDER, "Check the cohort tag and event type.")
        need(all(re.fullmatch(r"[A-Za-z0-9_.:-]+", row[k]) for k in ("visitor", "session")),
             "Use opaque visitor and session aliases.")
        at = _time(row["at"])
        need(at <= now, "Event occurs after the report time.")
        people[row["visitor"]].add((at, _ORDER.index(row["event"]), row["session"]))

    totals = dict.fromkeys(_COUNTS, 0)
    for events in people.values():
        first = {}
        for at, rank, _ in sorted(events):
            event = _ORDER[rank]
            if event == "start":
                need("visit" in first, "Start requires a visit.")
            elif event == "subscribe":
                need("start" in first and event not in first, "Expected a single payment after a start.")
            elif event in ("renew", "cancel", "refund"):
                need("subscribe" in first, "Billing change without a subscription.")
                if event == "renew":
                    need(at > first["subscribe"] and "cancel" not in first and "refund" not in first,
                         "Renewal requires an earlier active subscription.")
            first.setdefault(event, at)
        totals["arrivals"] += 1
        totals["starts"] += int("start" in first)
        if "subscribe" not in first:
            continue
        paid = first["subscribe"]
        mature = now - paid >= window
        observed = {k for k in ("renew", "cancel", "refund") if k in first and first[k] - paid <= window}
        totals["paid"] += 1
        totals["matured"] += int(mature)
        totals["refunds"] += int("refund" in observed)
        totals["cancellations"] += int("cancel" in observed)
        totals["retained"] += int(mature and observed == {"renew"})
    return dict(totals, horizon_days=horizon_days)


def decide(summary, cost):
    """Use acquisition spend and the entire paid cohort. Never infer causal lift."""
    need(type(cost) in (int, float) and 0 <= cost <= 1e9, "Invalid acquisition cost.")
    need(isinstance(summary, dict) and all(type(summary.get(k)) is int for k in _COUNTS),
         "Missing or invalid subscriber counts.")
    arrivals, starts, paid, matured, retained, refunds, cancellations = (summary[k] for k in _COUNTS)
    need(0 <= retained <= matured <= paid <= starts <= arrivals and
         0 <= refunds <= paid - retained and 0 <= cancellations <= paid - retained,
         "Inconsistent subscriber counts.")
    unit_cost = None
    if not arrivals:
        decision, reason = "Check access", "Verify placement and source tagging before judging demand."
    elif not starts:
        decision, reason = "Diagnose", "Verify the destination and first action before buying more traffic."
    elif not paid:
        decision, reason = "Diagnose", "Check the offer, checkout and payment attribution."
    elif matured < paid:
        decision, reason = "Wait", f"Only {matured} of {paid} payment windows have closed. Recheck later."
    elif not retained:
        decision, reason = "Rework", "Check renewal timing, failed payments, cancellations and refunds."
    else:
        unit_cost = round(cost / retained, 2)
        decision = "Retest"
        reason = f"{retained} of {paid} renewed and stayed. Verify repeatability on an independent cohort."
    return dict(decision=decision, reason=reason, cost_per_retained=unit_cost)
