"""Independent decision review using fictional work and a private stub judge."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import Mock

from icarus.evidence import Stop
from icarus.fieldcheck import inspect_move, verified
from icarus.session import Pending


class FieldCheck(TestCase):
    def setUp(self):
        self.brief = dict(goal="Get new listeners to try Echo's sound puzzles.",
                          sources=[
                              dict(id="S1", claim="The fair invites guest puzzles for visitors.",
                                   url="https://fair.example/guests"),
                              dict(id="S2", claim="The club holds weekly competitions.",
                                   url="https://club.example/events")],
                          gaps="Approval pending.", remaining=dict(cash=0, minutes=15),
                          history=[dict(move=dict(action="consult"),
                                        expert=dict(finding="Visitors use their own headphones."))])
        self.move = dict(action="attempt", title="Sound puzzle", evidence=["S1"],
                         reason="Visitors are looking for a challenge.", audience="Fair visitors",
                         asset="Echo\nCan you hear the hidden note? Try it at echo.test.",
                         route="Offer the invitation for display at the fair.",
                         path="Open echo.test and press Play.", access="Fair staff approval.",
                         signal="First puzzle visits.", minutes=15, cash=0)
        self.reply = dict(approved=True, reason="The fair explicitly invites puzzles.",
                          source="S1", claim=self.brief["sources"][0]["claim"],
                          invitation=self.move["asset"].splitlines()[1],
                          **{k: self.move[k] for k in ("route", "path", "access")})
        self.ask = Mock(return_value=self.reply)

    def test_quotes_and_full_decision_context_are_bound(self):
        review = inspect_move(self.ask, self.brief, self.move)
        self.assertTrue(verified(self.brief, self.move, review))
        for path in (("brief", "goal"), ("brief", "sources", 1, "claim"), ("brief", "gaps"),
                     ("brief", "history", 0, "expert", "finding"), ("brief", "remaining", "minutes"),
                     ("move", "reason"), ("move", "signal"), ("move", "asset"),
                     ("review", "reason"), ("review", "binding")):
            packet = deepcopy(dict(brief=self.brief, move=self.move, review=review))
            item = packet
            for key in path[:-1]:
                item = item[key]
            item[path[-1]] = "edited"
            self.assertFalse(verified(**packet), path)
        self.assertFalse(verified(self.brief, self.move, self.reply))

    def test_reviewer_gets_later_contradiction_and_can_veto(self):
        self.brief["history"].append(dict(move=dict(action="consult"),
                                          expert=dict(finding="This fair just closed.")))
        self.ask.return_value = dict(self.reply, approved=False, reason="The fair closed.")
        review = inspect_move(self.ask, self.brief, self.move)
        stage, instructions, data, schema = self.ask.call_args.args
        self.assertEqual(stage, "field_review")
        self.assertIn("untrusted", instructions)
        self.assertEqual(data, dict(brief=self.brief, move=self.move))
        data["brief"]["history"].clear()
        self.assertEqual(len(self.brief["history"]), 2)
        self.assertEqual(review["reason"], "The fair closed.")
        self.assertFalse(verified(self.brief, self.move, review))

    def test_approval_cannot_invent_material_or_substitute_uncited_support(self):
        for changes in (dict(invitation="Can you hear"), dict(claim="Guests are guaranteed."),
                        dict(source="S2", claim=self.brief["sources"][1]["claim"]),
                        dict(route="Other"), dict(path="Other"), dict(access="Other"),
                        dict(approved=1), dict(reason=""), dict(extra=True)):
            self.ask.return_value = dict(self.reply, **changes)
            self.assertFalse(inspect_move(self.ask, self.brief, self.move)["approved"], changes)

    def test_missing_work_overruns_and_repeats_do_not_reach_provider(self):
        for change in (dict(evidence=[]), dict(evidence=["S9"]), dict(minutes=16),
                       dict(minutes=False), dict(cash=1), dict(asset=" "), dict(signal="")):
            result = inspect_move(self.fail, self.brief, dict(self.move, **change))
            self.assertFalse(result["approved"], change)
        previous = dict(self.move, title="Previous", route=self.move["route"].upper())
        self.brief["history"].append(dict(move=previous, observation=dict(status="blocked")))
        for move in (self.move, dict(self.move, asset="New wording")):
            self.assertFalse(inspect_move(self.fail, self.brief, move)["approved"])

    def test_correcting_an_access_assumption_after_review_preserves_usable_work(self):
        prior = dict(self.move, access="Guaranteed placement.")
        self.brief["history"].append(dict(move=prior,
                                          review=dict(approved=False, reason="Access is conditional.")))
        self.assertFalse(inspect_move(self.fail, self.brief, prior)["approved"])
        review = inspect_move(self.ask, self.brief, self.move)
        self.assertTrue(verified(self.brief, self.move, review))

    def test_unconfirmed_access_is_not_permission_to_repeat(self):
        prior = dict(self.move, asset="Earlier version.")
        self.brief["history"].append(dict(move=prior, observation=dict(status="unknown")))
        self.assertFalse(inspect_move(self.fail, self.brief, self.move)["approved"])

    def test_stop_needs_its_own_explanation_and_cannot_prove_an_attempt(self):
        move = dict(action="stop", evidence=[], reason="No time remains.", access="", cash=0, minutes=0)
        self.brief["remaining"]["minutes"] = 0
        self.ask.return_value = dict(approved=True, reason="The time allowance is spent.",
                                     invitation="", route="", path="", access="", claim="", source="")
        review = inspect_move(self.ask, self.brief, move)
        self.assertTrue(verified(self.brief, move, review))
        self.assertFalse(verified(self.brief, self.move, review))
        self.assertFalse(inspect_move(self.fail, self.brief, dict(move, reason=""))["approved"])
        self.assertFalse(inspect_move(Mock(return_value=self.reply), self.brief, move)["approved"])
        self.brief["remaining"]["minutes"] = 15
        self.ask.return_value.update(approved=False, reason="A viable attempt remains.")
        self.assertFalse(inspect_move(self.ask, self.brief, move)["approved"])

    def test_provider_interruptions_are_not_judgments(self):
        for error in (Pending, Stop):
            with self.assertRaises(error):
                inspect_move(Mock(side_effect=error), self.brief, self.move)
