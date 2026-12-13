"""Simulated editorial handoff. Mechanical failures must survive a permissive reviewer."""
from unittest import TestCase

from icarus import work
from icarus.model import validate


class Pieces(TestCase):
    def exercise(self,role,production,pieces,challenge=False):
        def answer(schema, payload, **kw):
            self.assertEqual(payload["production"],production)
            out = dict(finding="Fictional review.",work="Hold for missing asset." if challenge else "Notes.",
                       challenge=challenge,source_ids=[],pieces=pieces)
            validate(out,schema)
            return out
        spec = dict(goal="Try the fictional ink timer.",jobs=[
            dict(operator=role,writer="generalist",question="Prepare one test.",data=dict(production=production))])
        return work.run_jobs(work.prepare(spec),"2026-12-14",answer)[0]

    def test_two_openings_one_shared_body(self):
        pieces = dict(opening_a="Show the clock",opening_b="Show the result",shared_footage="Time a blot test.",
                      shared_invitation="Try timing one line.",measurement="Completed tests per viewer")
        self.assertFalse(self.exercise("ad_analysis",{},pieces)["challenge"])
        pieces["opening_b"] = "SHOW   the clock"
        self.assertTrue(self.exercise("ad_analysis",{},pieces)["challenge"])

    def test_link_label_and_destination_freeze_independently(self):
        cfg = dict(anchor_text="ink dry timer",destination="https://blot.example/try",title_limit=32)
        pieces = dict(title="Wait for the ink",answer="Press with a clean scrap.",anchor_text="ink dry timer")
        result = self.exercise("search_copy",cfg,pieces)
        self.assertIn("[ink dry timer](https://blot.example/try)",result["work"])
        for change in (dict(anchor_text="ink dry"),dict(title="x"*33),dict(answer="https://unexpected.example")):
            self.assertTrue(self.exercise("search_copy",cfg,dict(pieces,**change))["challenge"])

    def test_one_screenshot_change_other_text_fixed(self):
        pieces = dict(app_name="Dry Ink",subtitle="Test a line",screenshot_a="Time it",screenshot_b="Ready to turn?",
                      measurement="First downloads per listing visitor")
        config = dict(store="ios")
        self.assertFalse(self.exercise("store_copy",config,pieces)["challenge"])
        self.assertTrue(self.exercise("store_copy",config,dict(pieces,subtitle="x"*31))["challenge"])
        self.assertTrue(self.exercise("store_copy",config,dict(pieces,screenshot_b="Time it"))["challenge"])

    def test_locale_budget_and_placeholders(self):
        cfg = dict(locale="fr-CA",limit=40,original="Test {ink} in %d steps")
        parts = dict(invitation="Testez {ink} en %d étapes",button="Essayer",native_review="Check Start")
        self.assertFalse(self.exercise("localization",cfg,parts)["challenge"])
        for text in ("Testez {ink} en %s étapes","Testez {ink} {ink} %d","a"*42+"{ink} %d"):
            self.assertTrue(self.exercise("localization",cfg,dict(parts,invitation=text))["challenge"])
        held = self.exercise("localization",cfg,{k:"" for k in parts},True)
        self.assertTrue(held["challenge"])
        self.assertIn("missing asset",held["work"])
