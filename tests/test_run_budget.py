from copy import deepcopy
from unittest import TestCase

from icarus.commitments import totals
from icarus.evidence import Stop
from icarus.run_budget import balances, check


def trial(name, hours):
    return dict(name=name, audience="Readers", execution="Review a page", why="Check reactions",
                sources=[], timing="First day", first_usd=.10, later_usd=.20, hours=hours,
                economics="Unknown", release="Observed use", stop="No response")


class RunBudget(TestCase):
    def setUp(self):
        self.plan = dict(recommendation="Small trial", reasoning="Test the invitation",
                         experiments=[trial("First", .049), trial("Second", .101)],
                         resources=[], alternatives="Other invitations", risks="Low traffic",
                         learning="Which invitation works", reinvestment="Wait for results")
        self.limits = dict(cash=1, hours=.15)
        totals(self.plan, self.limits, set())
        self.event = dict(experiment="First", cash=.10, minutes=1, status="held")

    def test_replay_consumes_from_initial_first_and_keeps_holds_separate(self):
        events = [dict(self.event, cash=.03, status="spent"), self.event]
        before = deepcopy((self.plan, self.limits, events))
        result = balances(self.plan, self.limits, events)
        self.assertEqual(result, dict(ceiling=1, spent=.03, held=.10, minutes=6, by_experiment={
            "First": dict(initial=0, conditional=.17, minutes=0),
            "Second": dict(initial=.10, conditional=.20, minutes=6)}))
        self.assertEqual(before, (self.plan, self.limits, events))
        self.assertEqual(result, balances(self.plan, self.limits, events))

    def test_release_requires_evidence_and_reason_only_for_conditional_part(self):
        result = balances(self.plan, dict(cash=None, hours=None), [dict(self.event, cash=.03)])
        self.assertIsNone(result["ceiling"])
        original = deepcopy(result)
        check(result, "First", .07, 1, "", False)
        check(result, "First", .27, 1, "First use confirmed", True)
        for release, observed in (("  ", True), ("Observed", False), ("Observed", 1)):
            with self.assertRaises(Stop):
                check(result, "First", .08, 1, release, observed)
        self.assertEqual(result, original)

    def test_replay_and_proposals_reject_overruns_and_invalid_costs(self):
        result = balances(self.plan, self.limits, [self.event])
        for changes in (dict(cash=.21), dict(minutes=2), dict(experiment="first"),
                        dict(cash=.001), dict(minutes=True), dict(minutes=-1),
                        dict(cash=False), dict(cash=-1), dict(cash=float("nan"))):
            bad = dict(self.event, **changes)
            with self.subTest(changes=changes):
                with self.assertRaises(Stop):
                    balances(self.plan, self.limits, [self.event, bad])
                with self.assertRaises(Stop):
                    check(result, bad["experiment"], bad["cash"], bad["minutes"], "Good", True)
        with self.assertRaises(Stop):
            balances(self.plan, self.limits, [dict(self.event, status="approved")])
