"""Describe two periods using baseline exposure shares. No forecasts or model calls."""
from decimal import Decimal
from fractions import Fraction

from ..commitments import _cents
from ..evidence import need, nonempty

# Each pair is the event count and the quantity giving it weight.
_FIELDS = {"ctr": ("clicks", "impressions"), "first_use_rate": ("first_uses", "visitors"),
           "cost_per_start": ("starts", "spend_usd")}


def _period(rows, metric):
    event, weight = _FIELDS[metric]
    need(isinstance(rows, dict) and 1 <= len(rows) <= 100, "Supply up to 100 segments per period.")
    values = {}
    for key, row in rows.items():
        need(nonempty(key) and key.isprintable() and key == key.strip() and len(key) <= 80
             and isinstance(row, dict) and set(row) == {event, weight},
             "Use stable segment keys and the two metric fields.")
        n = row[event]
        d = _cents(row[weight]) if weight == "spend_usd" else row[weight]
        need(type(n) is int and type(d) is int and 0 <= n <= 10**15 and 0 < d <= 10**15
             and (weight == "spend_usd" or n <= d),
             "Check segment counts and positive exposure. Unknown is not zero.")
        values[key] = (n, d)
    return values


def _change(value, base):
    return f"{float(100*(value/base-1)):+.1f}%" if base else "undefined from zero"


def compare(data, windows=None):
    need(isinstance(data, dict) and set(data) == {"metric","before","after","complete","comparable"}
         and data["complete"] is True and data["comparable"] is True,
         "Verify complete reporting and comparable events, periods and segment definitions.")
    metric = data["metric"]
    need(isinstance(metric, str) and metric in _FIELDS, "Choose ctr, first_use_rate or cost_per_start.")
    cost = metric == "cost_per_start"
    old, new = (_period(data[k], metric) for k in ("before", "after"))
    need(old.keys() == new.keys(), "Segment coverage changed. Verify the full comparison first.")
    totals = [tuple(map(sum, zip(*p.values()))) for p in (old, new)]
    if windows is not None:
        need(cost, "For a budget review use starts and spend for the same two weeks.")
        for (n, d), week in zip(totals, windows):
            need(week.get("starts") == n and week.get("days") == 7
                 and Decimal(week["spend_usd"]) * 100 == d,
                 "Reconcile each segment breakdown to seven complete days of spend and starts.")
    (n0, d0), (n1, d1) = totals
    base, current = Fraction(n0,d0), Fraction(n1,d1)
    fixed = sum(Fraction(old[k][1],d0) * Fraction(*new[k]) for k in old)
    worse = [k for k in old if Fraction(*new[k]) < Fraction(*old[k])]
    share = sum(new[k][1] for k in worse) / d1
    shifted = max(sorted(old), key=lambda k: abs(new[k][1]*d0 - old[k][1]*d1))
    unit = "spend" if cost else _FIELDS[metric][1]
    label = {"ctr":"CTR", "first_use_rate":"First-use rate", "cost_per_start":"Cost per start"}[metric]
    if cost:
        # Rates are starts per cent. Invert only after weighting.
        def show(rate):
            if not rate:
                return "undefined (zero starts)"
            cents = 1 / rate
            if cents < 1:
                return "under USD 0.01"
            whole, remainder = divmod(cents.numerator, cents.denominator)
            rounded = whole + int(2 * remainder >= cents.denominator)
            return f"USD {rounded // 100}.{rounded % 100:02d}"
        def change(rate):
            return _change(1/rate, 1/base) if base and rate else "undefined"
    else:
        def show(rate):
            return f"{float(100*rate):.4f}%"
        def change(rate):
            return _change(rate, base)
    headline = (f"{label} moved from {show(base)} to {show(current)} ({change(current)}). "
                f"At prior shares it would be {show(fixed)} ({change(fixed)}).")
    if current > base >= fixed:
        headline += " The apparent improvement disappears at the earlier mix."
    elif current < base <= fixed:
        headline += " The apparent decline disappears at the earlier mix."
    detail = (f"Lower yield in {len(worse)} of {len(old)} segments, "
              f"representing {share:.1%} of current {unit}.")
    if old[shifted][1]*d1 != new[shifted][1]*d0:
        detail += (f" Largest share movement for {shifted} "
                   f"({old[shifted][1]/d0:.1%} to {new[shifted][1]/d1:.1%}).")
    lines = [headline, detail, "Descriptive only. This does not establish cause or authorize spending."]
    for k in sorted(old):
        lines.append(f"{k} — {show(Fraction(*old[k]))} to {show(Fraction(*new[k]))}. "
                     f"Shares {old[k][1]/d0:.1%} to {new[k][1]/d1:.1%}.")
    return dict(finding=headline, detail=detail, report="\n".join(lines),
                mix_check_passed=bool(base and fixed >= base and current >= base))
