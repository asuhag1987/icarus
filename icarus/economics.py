"""Compare hypothetical first actions by new users in seven days from approval."""
from fractions import Fraction
from math import ceil, inf
from sys import float_info

from .evidence import need, nonempty


CONFIDENCE = ("low", "medium", "high")


def _amount(value):
    return type(value) in (int, float) and 0 <= value <= float_info.max


def _dimensions(route):
    need(all(_amount(route.get(k)) for k in ("cash", "hours", "first_hours", "low", "base", "high")),
         "Use finite, nonnegative costs, times and start estimates.")
    need(route["hours"] > 0, "Include team effort for every route.")
    need(route["low"] <= route["base"] <= route["high"], "Order the low, base and high estimates.")
    need(route.get("confidence") in CONFIDENCE, "Use low, medium or high confidence.")
    # A zero base has no likely first action in this window. It cannot win on speed.
    first = route["first_hours"] if route["base"] else inf
    need(not route["base"] or 0 < first <= 7 * 24, "Place the first likely start within seven days.")
    return (route["low"], route["base"], route["high"], -route["cash"], -route["hours"],
            -first, CONFIDENCE.index(route["confidence"]))


def _fits(route, limits):
    if any(route[k] > cap for k, cap in limits.items() if cap is not None):
        return False
    if any(route[k] > 0 for k, cap in limits.items() if cap is None):
        return None
    return True


def _rate(amount, units):
    rate = amount / units
    need(not amount or 0 < rate < inf, "Rate outside the supported numeric range.")
    return rate


def _match(amount, picked_amount, picked_starts):
    # Use the stated decimals so that an exact tie never costs one extra start.
    if not amount or not picked_amount:
        return None
    return ceil(Fraction(str(amount)) * Fraction(str(picked_starts)) / Fraction(str(picked_amount)))


def evaluate(plan, limits):
    """Return one row per route, in order. Rates use the base scenario.

    Feasibility stays unknown for missing caps on required resources unless a
    known cap is exceeded. A dominant route must improve at least one dimension
    without worsening any. The two match thresholds are whole starts needed to
    equal or beat the pick's starts per team hour and per USD independently.
    A cash comparison requires positive spending on both sides.
    """
    need(isinstance(limits, dict) and limits.keys() == {"cash", "hours"}
         and all(v is None or _amount(v) for v in limits.values()), "Supply valid cash and hours limits.")
    need(isinstance(plan, dict) and isinstance(plan.get("routes"), list), "Supply routes to compare.")
    routes = plan["routes"]
    dimensions = {}
    for route in routes:
        need(isinstance(route, dict) and nonempty(route.get("name")) and route["name"] not in dimensions,
             "Use distinct route names.")
        dimensions[route["name"]] = _dimensions(route)
    pick = next((r for r in routes if r["name"] == plan.get("pick")), None)
    need(pick, "Pick a route by its exact name.")

    rows = []
    for route in routes:
        scores = dimensions[route["name"]]
        better = [name for name, other in dimensions.items()
                  if other != scores and all(a >= b for a, b in zip(other, scores))]
        cash, hours, base = route["cash"], route["hours"], route["base"]
        rows.append(dict(cost_per_start=_rate(cash, base) if base else None,
                         starts_per_hour=_rate(base, hours), feasible=_fits(route, limits),
                         dominated_by=better, starts_to_match=_match(hours, pick["hours"], pick["base"]),
                         cash_starts_to_match=_match(cash, pick["cash"], pick["base"])))
    return rows
