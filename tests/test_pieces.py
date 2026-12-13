"""Simulated editorial handoff. Mechanical failures must survive a permissive reviewer."""
from unittest import TestCase
from pathlib import Path
from icarus.evidence import read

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

    def test_full_production_request(self):
        path = Path(__file__).resolve().parents[1]/"examples"/"desk-production.json"
        spec = work.prepare(read(path))
        calls = []
        def ask(payload,schema,stage,**_):
            calls.append(stage)
            result = dict(finding="Fictional trial.",work="One private test.",
                          challenge=False,source_ids=[payload["sources"][0]["id"]])
            if "pieces" in schema["properties"]:
                parts = {k:"Draft "+k for k in schema["properties"]["pieces"]["properties"]}
                if "anchor_text" in parts:
                    parts["anchor_text"] = "ink dry timer"
                result["pieces"] = parts
            validate(result,schema)
            return result
        jobs = work.run_jobs(spec,"2026-12-14",ask)
        self.assertEqual(len(calls),8)
        self.assertTrue(all(not j["challenge"] for j in jobs))
        self.assertEqual(sum(len(j["artifacts"]) for j in jobs),12)

    def test_two_openings_one_shared_body(self):
        pieces = dict(opening_a="Show the clock",opening_b="Show the result",shared_footage="Time a blot test.",
                      shared_invitation="Try timing one line.",measurement="Completed tests per viewer")
        self.assertFalse(self.exercise("ad_analysis",{},pieces)["challenge"])
        pieces["opening_b"] = "SHOW   the clock"
        self.assertTrue(self.exercise("ad_analysis",{},pieces)["challenge"])

    def test_link_label_and_destination_freeze_independently(self):
        cfg = dict(anchor_text="ink dry timer",destination="https://blot.example/try",title_limit=32)
        pieces = dict(title="Wait for the ink",answer="Press with a clean scrap.",anchor_text="ink dry timer",measurement="First uses per visit.")
        result = self.exercise("search_copy",cfg,pieces)
        self.assertIn("[ink dry timer](https://blot.example/try)",result["work"])
        for change in (dict(anchor_text="ink dry"),dict(title="x"*33),dict(answer="https://unexpected.example")):
            self.assertTrue(self.exercise("search_copy",cfg,dict(pieces,**change))["challenge"])

    def test_extra_domains_and_malformed_destination(self):
        cfg = dict(anchor_text="timer",destination="https://blot.example/try",title_limit=32)
        p = dict(title="Ink",answer="Check on scrap.",anchor_text="timer",measurement="Test the trial link.")
        self.assertTrue(self.exercise("search_copy",cfg,dict(p,answer="Go to other.example"))["challenge"])
        self.assertTrue(self.exercise("search_copy",dict(cfg,destination="https://[broken"),p)["challenge"])

    def test_one_screenshot_change_other_text_fixed(self):
        pieces = dict(app_name="Dry Ink",subtitle="Test a line",screenshot_a="Time it",screenshot_b="Ready to turn?",
                      measurement="First downloads per listing visitor")
        config = dict(store="ios")
        self.assertFalse(self.exercise("store_copy",config,pieces)["challenge"])
        self.assertTrue(self.exercise("store_copy",config,dict(pieces,subtitle="x"*31))["challenge"])
        self.assertTrue(self.exercise("store_copy",config,dict(pieces,screenshot_b="Time it"))["challenge"])

    def test_text_substitution_order(self):
        cfg = dict(locale="fr-CA",limit=100,original="%s has %d tests for {name} {0} %@ %.2f")
        parts = dict(button="Essayer", native_review="Review phrasing", invitation="{name} %s a %d tests {0} %@ %.2f")
        self.assertFalse(self.exercise("localization",cfg,parts)["challenge"])
        for text in ("{name} %d tests pour %s {0} %@ %.2f", "{name} %s a %d tests", "{name} %s a %d tests {0} %@"):
            self.assertTrue(self.exercise("localization",cfg,dict(parts,invitation=text))["challenge"])

    def test_locale_budget_and_placeholders(self):
        cfg = dict(locale="fr-CA",limit=40,original="Test {ink} in %d steps")
        parts = dict(invitation="Testez {ink} en %d étapes",button="Essayer",native_review="Check Start")
        self.assertFalse(self.exercise("localization",cfg,parts)["challenge"])
        for text in ("Testez {ink} en %s étapes","Testez {ink} {ink} %d","a"*42+"{ink} %d"):
            self.assertTrue(self.exercise("localization",cfg,dict(parts,invitation=text))["challenge"])
        held = self.exercise("localization",cfg,{k:"" for k in parts},True)
        self.assertTrue(held["challenge"])
        self.assertIn("missing asset",held["work"])
