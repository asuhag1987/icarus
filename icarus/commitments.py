"""Check proposed monthly commitments. No funds are reserved or released."""
from fractions import Fraction
from sys import float_info

from .evidence import Stop, need, nonempty
from .model import TEXT, array, record
from .workforce import checked


AMOUNT={"type":"number"}
TEST=record(name=TEXT, audience=TEXT, execution=TEXT, why=TEXT, sources=array(TEXT),
            timing=TEXT, first_usd=AMOUNT, later_usd=AMOUNT, hours=AMOUNT,
            economics=TEXT, release=TEXT, stop=TEXT)
ASK=record(need=TEXT, owner=TEXT, when=TEXT, alternative=TEXT)
PLAN=record(recommendation=TEXT, reasoning=TEXT, experiments=array(TEST),
            resources=array(ASK), alternatives=TEXT, risks=TEXT, learning=TEXT, reinvestment=TEXT)


def _amount(value):
    need(type(value) in (int, float) and 0 <= value <= float_info.max,
         "Use finite, nonnegative amounts for cash and hours.")
    return Fraction(str(value))


def _cents(value):
    cents = _amount(value) * 100
    need(cents.denominator == 1, "Specify USD amounts in whole cents.")
    return int(cents)


def _usd(cents):
    need(cents <= int(float_info.max) * 100, "Cash total exceeds the supported range.")
    value = cents / 100
    need(_cents(value) == cents, "Cash total would lose cents in the report.")
    return value


def totals(plan, limits, source_ids):
    """Return proposed USD and team hours if every conditional release occurs.

    Held cash is the unallocated remainder after all releases. An unspecified
    cash limit leaves this remainder unknown even for a zero-cost proposal.
    """
    try:
        checked(plan, PLAN)
    except (TypeError, ValueError, OverflowError):
        raise Stop("Use valid JSON and finite numbers in the proposal.") from None
    need(isinstance(limits, dict) and limits.keys() == {"cash", "hours"},
         "Supply both limits, using null for an unspecified limit.")
    cash = None if limits["cash"] is None else _cents(limits["cash"])
    capacity = None if limits["hours"] is None else _amount(limits["hours"])
    need(isinstance(source_ids, (list, set, frozenset)) and all(map(nonempty, source_ids)),
         "Supply valid source IDs.")
    known = set(source_ids)
    need(plan["experiments"], "Propose at least one experiment.")
    for record in (plan, *plan["resources"], *plan["experiments"]):
        for field, value in record.items():
            if isinstance(value, str):
                need(nonempty(value), f"Complete the {field} field.")

    names = set()
    initial = conditional = 0
    hours = Fraction()
    for test in plan["experiments"]:
        name = " ".join(test["name"].casefold().split())
        need(name not in names, "Give each experiment a distinct name.")
        names.add(name)
        refs = test["sources"]
        need(set(refs) <= known and len(set(refs)) == len(refs),
             "Use distinct supplied source IDs or an empty list for an unproven test.")
        initial += _cents(test["first_usd"])
        conditional += _cents(test["later_usd"])
        effort = _amount(test["hours"])
        need(effort > 0, "Include positive team hours for each experiment.")
        hours += effort

    maximum = initial + conditional
    need(cash is None or maximum <= cash,
         "All initial and conditional amounts together must fit the monthly cash limit.")
    need(capacity is None or hours <= capacity, "Combined team hours exceed the hours limit.")
    need(hours <= float_info.max, "Total hours exceed the supported range.")
    return dict(initial=_usd(initial), conditional=_usd(conditional), maximum=_usd(maximum),
                held=None if cash is None else _usd(cash - maximum), hours=float(hours))
