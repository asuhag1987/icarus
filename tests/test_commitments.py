"""Offline checks of proposed commitments across a whole monthly plan."""
from copy import deepcopy
from unittest import TestCase

from icarus.commitments import totals
from icarus.evidence import Stop


def experiment(name="A", **changes):
    base = dict(name=name, audience="New users", execution="Trial", why="Test the assumption",
                sources=["S1"], timing="Week one", first_usd=.10, later_usd=.20, hours=.1,
                economics="Uncertain", release="After review", stop="No first actions")
    return dict(base, **changes)


def proposal(*experiments):
    return dict(recommendation="Request approval", reasoning="Resolve uncertainty",
                experiments=list(experiments), alternatives="Wait", risks="Limited access",
                learning="Compare first actions", reinvestment="Review before expanding",
                resources=[dict(need="Time", owner="Team", when="Day one", alternative="Wait")])


class Commitments(TestCase):
    def test_cash_and_hours_balance_across_every_release(self):
        plan = proposal(experiment(), experiment("B", first_usd=.20, later_usd=.01, hours=.2))
        original = deepcopy(plan)
        limits = dict(cash=.80, hours=.3)
        self.assertEqual(totals(plan, limits, {"S1"}),
                         dict(initial=.30, conditional=.21, maximum=.51, held=.29, hours=.3))
        self.assertEqual(totals(plan, dict(limits, cash=.51), ["S1"])["held"], 0)
        self.assertEqual(plan, original)
        self.assertEqual(limits, dict(cash=.80, hours=.3))
        for low in (dict(cash=.50, hours=None), dict(cash=None, hours=.29)):
            with self.subTest(limits=low), self.assertRaises(Stop):
                totals(plan, low, {"S1"})

    def test_unspecified_and_zero_are_distinct_even_for_free_tests(self):
        limits = dict(cash=None, hours=None)
        self.assertEqual(totals(proposal(experiment()), limits, ["S1"]),
                         dict(initial=.10, conditional=.20, maximum=.30, held=None, hours=.1))
        free = proposal(experiment(first_usd=0, later_usd=0))
        self.assertIsNone(totals(free, limits, ["S1"])["held"])
        self.assertEqual(totals(free, dict(limits, cash=0), ["S1"])["held"], 0)
        with self.assertRaises(Stop):
            totals(free, dict(limits, hours=0), ["S1"])
        for key in ("first_usd", "later_usd"):
            paid = deepcopy(free)
            paid["experiments"][0][key] = .01
            with self.subTest(key=key), self.assertRaises(Stop):
                totals(paid, dict(limits, cash=0), ["S1"])

    def test_unproven_experiments_can_have_no_sources_and_no_fixed_count(self):
        limits = dict(cash=None, hours=None)
        plan = proposal(*(experiment(str(i), sources=[]) for i in range(12)))
        plan["resources"] = []
        self.assertEqual(totals(plan, limits, [])["maximum"], 3.60)
        for refs in (["S2"], ["S1", "S1"], ["S1", "S2"], [" "], "S1"):
            with self.subTest(refs=refs), self.assertRaises(Stop):
                totals(proposal(experiment(sources=refs)), limits, ["S1"])

    def test_complete_fields_and_distinct_names(self):
        limits = dict(cash=None, hours=None)
        incomplete = proposal(experiment())
        incomplete["resources"][0]["alternative"] = " "
        missing = proposal(experiment())
        del missing["experiments"][0]["sources"]
        for plan in (proposal(), proposal(experiment("Test A"), experiment(" test   a ")),
                     incomplete, missing, dict(proposal(experiment()), recommendation="\n"),
                     proposal(experiment(release=" ")), dict(proposal(experiment()), held=1)):
            with self.subTest(plan=plan), self.assertRaises(Stop):
                totals(plan, limits, {"S1"})

    def test_reject_invalid_amounts_and_non_cent_cash(self):
        limits = dict(cash=None, hours=None)
        for bad in (-1, True, "2", float("inf"), float("nan"), 10**500):
            for key in ("first_usd", "later_usd", "hours"):
                with self.subTest(key=key, bad=bad), self.assertRaises(Stop):
                    totals(proposal(experiment(**{key: bad})), limits, ["S1"])
            for key in limits:
                with self.subTest(limit=key, bad=bad), self.assertRaises(Stop):
                    totals(proposal(experiment()), dict(limits, **{key: bad}), ["S1"])
        for changes in (dict(hours=0), dict(first_usd=.001), dict(later_usd=.009),
                        dict(first_usd=10**15, later_usd=.01)):
            with self.subTest(changes=changes), self.assertRaises(Stop):
                totals(proposal(experiment(**changes)), limits, ["S1"])
        for bad_limits in (None, {}, dict(cash=1), dict(cash=.301, hours=1)):
            with self.subTest(limits=bad_limits), self.assertRaises(Stop):
                totals(proposal(experiment()), bad_limits, ["S1"])
