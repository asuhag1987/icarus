from copy import deepcopy
from unittest import TestCase

from icarus.economics import evaluate
from icarus.evidence import Stop


def route(name, **changes):
    row = dict(name=name, cash=12, hours=4, first_hours=8, low=1, base=3, high=6, confidence="medium")
    return dict(row, **changes)


def compare(*routes, cash=None, hours=None, pick="A"):
    return evaluate(dict(routes=list(routes), pick=pick), dict(cash=cash, hours=hours))


class Economics(TestCase):
    def test_independent_thresholds_follow_pick_and_input_order(self):
        routes = [route("B", cash=9, hours=2), route("A")]
        original = deepcopy(routes)
        other, pick = compare(*routes, cash=12, hours=4)
        self.assertEqual(routes, original)
        self.assertEqual(other["starts_to_match"], 2)
        self.assertEqual(other["cash_starts_to_match"], 3)
        self.assertEqual(pick, dict(cost_per_start=4, starts_per_hour=.75, feasible=True,
                                    dominated_by=["B"], starts_to_match=3, cash_starts_to_match=3))
        other, pick = compare(route("B", cash=.1, hours=.1), route("A", cash=.3, hours=.3))
        self.assertEqual((other["starts_to_match"], other["cash_starts_to_match"]), (1, 1))

    def test_zero_cost_and_no_likely_start_are_distinct(self):
        free = route("A", cash=0, low=0, base=.25, first_hours=168)
        none = route("B", low=0, base=0, first_hours=0)
        a, b = compare(free, none, hours=4)
        self.assertIs(a["feasible"], True)
        self.assertIsNone(b["feasible"])
        self.assertEqual((a["cost_per_start"], a["starts_per_hour"]), (0, .0625))
        self.assertEqual((b["cost_per_start"], b["starts_per_hour"]), (None, 0))
        self.assertEqual(b["dominated_by"], ["A"])
        self.assertEqual(b["starts_to_match"], 1)
        self.assertIsNone(b["cash_starts_to_match"])
        a, b = compare(free, none, pick="B", cash=0)
        self.assertIsNone(a["cash_starts_to_match"])
        self.assertEqual(a["starts_to_match"], 0)
        self.assertIsNone(a["feasible"])
        self.assertIs(b["feasible"], False)
        self.assertIs(compare(free, hours=0)[0]["feasible"], False)

    def test_ties_and_tradeoffs_never_force_a_choice(self):
        for change in [dict(low=0), dict(base=2), dict(high=5), dict(hours=5),
                       dict(cash=13), dict(first_hours=9), dict(confidence="low")]:
            with self.subTest(change=change):
                a, b = compare(route("A"), route("B", **change))
                self.assertEqual(a["dominated_by"], [])
                self.assertEqual(b["dominated_by"], ["A"])
                change["cash" if "cash" not in change else "hours"] = 1
                for row in compare(route("A"), route("B", **change)):
                    self.assertEqual(row["dominated_by"], [])
        a, b, c = compare(route("A"), route("B"), route("C", confidence="low"))
        self.assertEqual(a["dominated_by"], [])
        self.assertEqual(b["dominated_by"], [])
        self.assertEqual(c["dominated_by"], ["A", "B"])

    def test_invalid_assumptions_fail_closed(self):
        for change in [dict(low=4), dict(high=2), dict(first_hours=0), dict(first_hours=169),
                       dict(hours=0), dict(hours=1e-320), dict(confidence="unknown")]:
            with self.subTest(change=change), self.assertRaises(Stop):
                compare(route("A", **change))
        for bad in [-1, True, "4", float("nan"), float("inf"), 10**500]:
            for key in ("cash", "hours", "first_hours", "low", "base", "high"):
                with self.subTest(key=key, value=bad), self.assertRaises(Stop):
                    compare(route("A", **{key: bad}))
                if key in ("cash", "hours"):
                    with self.assertRaises(Stop):
                        compare(route("A"), **{key: bad})
        for routes in [[], [route("A"), route("A")], [route("a")], [{}]]:
            with self.assertRaises(Stop):
                compare(*routes)
