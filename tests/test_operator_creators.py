import unittest
from unittest.mock import Mock

from icarus.evidence import Stop
from icarus.operators import creators


class CreatorTests(unittest.TestCase):
    def setUp(self):
        self.row = dict(name="Rain Notes", source_id="S1", views=[500, 1000, 50000],
                        tags=["garden", "rain"], likes=91, comments=9, quote_usd=25,
                        contact="Public business form", rights="One organic post", distribution=True)
        self.brief = dict(goal="Help gardeners plan planting.", as_of="2026-12-13T12:00:00Z",
                          remaining=dict(cash=25, minutes=20), question="Who can show this?",
                          deliverable="Partnership test", sources=[
                              dict(id="S1", claim="Shows weekly garden planning.", url="https://example.org/work"),
                              dict(id="S2", claim="Private sample two.", url="https://example.org/two")])
        self.reply = dict(pick="S1", evidence="weekly garden planning",
                          reason="Shows gardeners making decisions every week.",
                          inquiry="Would you show this when you plan next week's beds?",
                          creator_brief="Show the planting calendar next to the garden.",
                          invitation="Plan your next planting with the calendar.",
                          test="One disclosed trial. Stop if nobody tries the calendar.")
        self.ask = Mock(return_value=self.reply)

    def call(self, *rows):
        return creators.run(self.brief, {"candidates": list(rows)}, self.ask)

    def test_quote_per_thousand_uses_typical_views_and_respects_authority(self):
        result = self.call(self.row)
        task = self.ask.call_args.kwargs
        self.assertEqual(task["stage"], "creator_review")
        candidate, = task["payload"]["candidates"]
        self.assertEqual(candidate["discovery_score"], 56)
        self.assertEqual(candidate["scenario_usd_per_1k"], "25.00")
        self.assertFalse(result["challenge"])
        self.assertEqual(result["source_ids"], ["S1"])
        self.assertEqual(result["artifacts"][1]["body"], self.reply["inquiry"])
        self.assertIn("separate permission", result["artifacts"][2]["body"])
        self.assertIn("No offer", result["work"])

    def test_public_copy_and_private_directions_are_separate(self):
        result = self.call(self.row)
        comparison, inquiry, brief, public, plan = [a["body"] for a in result["artifacts"]]
        self.assertEqual(public, "Sponsored. " + self.reply["invitation"])
        self.assertNotIn(public, result["work"])
        self.assertNotIn(self.row["contact"],str(result))
        self.assertIn("Quoted fee",brief)
        self.assertIn("honest outcome",brief)
        self.assertNotIn(self.row["contact"], str(self.ask.call_args.kwargs["payload"]))
        for private in (self.row["rights"], self.reply["test"], inquiry, "quote USD"):
            self.assertNotIn(private, public)
        for instruction in ("fictional data", "Never record real private sessions", "logins",
                            "account information", "Reposting", "specific channels and dates"):
            self.assertIn(instruction, brief)
        self.assertIn("distinct link", plan)
        self.assertIn("actual cost per first use", plan)
        self.assertIn("hold further spend", plan)
        self.assertIn("peak 50000 (50.00× median), mean 17166.7", comparison)

    def test_sponsorship_label_and_route_leak(self):
        text = "Paid partnership with Rain Notes. Try the calendar."
        self.ask.return_value = dict(self.reply, invitation=text)
        self.assertEqual(self.call(self.row)["artifacts"][3]["body"], text)
        self.ask.return_value = dict(self.reply, invitation="Use the public business form")
        with self.assertRaises(Stop):
            self.call(self.row)

    def test_zero_and_sparse_views_do_not_manufacture_economics(self):
        for views, phrase in (([0, 0, 30], "ratio unavailable"), ([0], "repeatability unknown")):
            result = self.call(dict(self.row, views=views))
            self.assertIn(phrase, result["artifacts"][0]["body"])
            self.assertIn("USD per 1k historical views unknown", result["artifacts"][0]["body"])

    def test_asset_is_not_distribution_and_unknown_price_basis_holds(self):
        asset = dict(self.row, distribution=False, rights="Content only")
        self.assertTrue(self.call(asset)["challenge"])
        self.ask.assert_not_called()
        unknown = dict(self.row)
        del unknown["distribution"]
        result = self.call(unknown)
        self.assertTrue(result["challenge"])
        self.assertIn("creator's account",result["work"])
        self.assertIsNone(self.ask.call_args.kwargs["payload"]["candidates"][0]["scenario_usd_per_1k"])
        asset.update(name="Viral Photos",source_id="S2",contact="Other agency",views=[1500000])
        self.assertFalse(self.call(self.row,asset)["challenge"])
        self.assertNotIn("Viral Photos",str(self.ask.call_args))

    def test_decline_needs_reason_but_no_test_or_outreach(self):
        self.ask.return_value = dict(self.reply, pick="", test="", reason="No distribution rights.")
        result = self.call(self.row)
        self.assertTrue(result["challenge"])
        self.assertEqual(result["finding"], "No distribution rights.")
        self.assertEqual(result["artifacts"], [])
        self.ask.return_value = dict(self.reply, test="")
        with self.assertRaises(Stop):
            self.call(self.row)

    def test_empty_unknown_and_over_budget(self):
        self.assertTrue(creators.run(self.brief, {}, self.ask)["challenge"])
        self.assertFalse(self.call(dict(self.row, quote_usd=25.01))["artifacts"])
        self.ask.assert_not_called()
        result = self.call(dict(name="Rain Notes", source_id="S1"))
        self.assertTrue(result["challenge"])
        self.assertIn("quote", result["work"])
        self.assertIn("rights", result["work"])
        self.assertIn("unknown", result["artifacts"][0]["body"])

    def test_suppress_opt_out_before_model_and_reject_ambiguous_identity(self):
        excluded = dict(name="Ferns", source_id="S2", opted_out=True)
        self.assertEqual(self.call(excluded, self.row)["source_ids"], ["S1"])
        self.assertNotIn("Ferns", str(self.ask.call_args))
        self.assertNotIn("Private sample", str(self.ask.call_args))
        with self.assertRaises(Stop):
            self.call(self.row, dict(excluded, contact="public BUSINESS form"))

    def test_decline_unsupported_match(self):
        self.ask.return_value = dict(self.reply, pick="")
        self.assertFalse(self.call(self.row)["artifacts"])
        for change in (dict(pick="S2"), dict(evidence="invented"), dict(invitation="")):
            self.ask.return_value = dict(self.reply, **change)
            with self.assertRaises(Stop):
                self.call(self.row)

    def test_organic_post_does_not_buy_paid_use_or_creator_handle_ads(self):
        data = dict(required_uses=["creator_handle_ads"],candidates=[
            dict(self.row,quoted_uses=["paid_reuse"])])
        row = creators.run(self.brief,data,self.ask)
        self.assertTrue(row["challenge"])
        self.ask.assert_not_called()
        data["candidates"][0].update(quoted_uses=["creator_handle_ads"],rights="Creator handle ads for a week")
        row = creators.run(self.brief,data,self.ask)
        self.assertFalse(row["challenge"])
        self.assertIn("creator_handle_ads",row["artifacts"][0]["body"])
        self.assertIn("No rights have been granted",row["artifacts"][2]["body"])

    def test_reject_bad_attachments(self):
        for change in (dict(quote_usd=True), dict(views=[-1]), dict(quote_usd=20.115),
                       dict(tags=12), dict(source_id="S9"), dict(opted_out="false")):
            with self.subTest(change=change), self.assertRaises(Stop):
                self.call(dict(self.row, **change))
        self.ask.assert_not_called()
