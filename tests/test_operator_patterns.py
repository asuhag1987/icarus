from unittest import TestCase
from unittest.mock import Mock, patch

from icarus.evidence import Stop
from icarus.operators import perform, protect


class Patterns(TestCase):
    def setUp(self):
        self.job = dict(posts=[], first_use="finish a first constellation map",
                        destination="https://example.invalid/try")
        self.brief = dict(question="Which structure should we test?", sources=[])
        self.add("walkthrough", 80, 100, 120)
        self.add("reveal first", 150, 300)
        self.ask = Mock(side_effect=AssertionError("No model calls"))

    def add(self, label, *counts, account="north"):
        for views in counts:
            sid = "S" + str(len(self.job["posts"]) + 1)
            self.job["posts"].append(dict(platform="Orbit", account=account, surface="clip",
                                          source_id=sid, age_hours=48, format=label, views=views))
            self.brief["sources"].append(dict(id=sid, claim=f"{label} · {views}",
                                              url="https://example.invalid/" + sid))

    def check(self):
        return perform("patterns", self.brief, self.job, self.ask)

    def test_paid_organic_and_engaged_counts_are_separate(self):
        for r in self.job["posts"]:
            r["paid"] = False
        self.job["posts"][-1]["paid"] = True
        self.assertTrue(self.check()["challenge"])
        self.job["posts"][-1].update(paid=False,metric="engaged_views")
        self.assertTrue(self.check()["challenge"])
        for r in self.job["posts"]:
            r["metric"] = "engaged_views"
        self.assertIn("engaged_views",self.check()["finding"])
        self.assertFalse(self.check()["challenge"])
        for row in self.job["posts"]:
            row["paid"] = True
        self.assertTrue(self.check()["challenge"])

    def test_repeat_and_famous_account(self):
        self.add("plain", 900000, 1000000, 1100000, account="big")
        self.add("surprise", 100000000, account="big")
        out = self.check()
        self.assertFalse(out["challenge"])
        self.assertIn("reveal first", out["finding"])
        self.assertIn("median 100, Q3 110", out["finding"])
        notes, plan = out["artifacts"]
        self.assertIn("isolated", notes["body"])
        for part in ("S4", "S5", "48h", "attribution", "both pairs", self.job["first_use"],
                     self.job["destination"], "installs"):
            self.assertIn(part, plan["body"])
        self.assertEqual(len(out["source_ids"]), 9)
        self.job["posts"].reverse()
        self.assertEqual(out, self.check())

    def test_reuploads_do_not_establish_a_repeated_format(self):
        self.job["posts"][-2]["asset_id"] = "Clip-01"
        self.job["posts"][-1]["asset_id"] = "clip-01"
        out = self.check()
        self.assertTrue(out["challenge"])
        self.assertIn("Reused media held out", str(out["artifacts"]))
        self.job["posts"].reverse()
        self.assertEqual(out, self.check())
        self.job["posts"][0]["asset_id"] = "clip-02"
        self.assertFalse(self.check()["challenge"])

    def test_no_pooling_across_cohorts_or_missing_counts(self):
        last = self.job["posts"][-1]
        for key, value in (("platform", "Sky"), ("account", "south"), ("surface", "live"),
                           ("age_hours", 24), ("views", None), ("age_hours", None)):
            with self.subTest(key=key):
                with patch.dict(last, {key: value}):
                    self.assertTrue(self.check()["challenge"])
        del last["views"]
        self.assertIn("Missing age or views", self.check()["artifacts"][0]["body"])

    def test_zero_median_wide_spread_and_minority(self):
        rows = self.job["posts"]
        with patch.dict(rows[2], views=400):
            self.assertTrue(self.check()["challenge"])
        with patch.dict(rows[0], views=0), patch.dict(rows[1], views=0):
            self.assertIn("zero comparison median", self.check()["artifacts"][0]["body"])
        self.add("reveal first", 2, 4)
        self.assertTrue(self.check()["challenge"])

    def test_opt_out_and_masked_peer_hold_whole_account(self):
        row = self.job["posts"][0]
        row.update(account="@NORTH", opted_out=True)
        self.assertFalse(self.check()["source_ids"])
        locked = protect(self.brief["sources"], [("patterns", self.job)])
        self.assertTrue(all(s["claim"] == "Excluded. Do not use." for s in locked))
        row["opted_out"] = False
        self.brief["sources"][0]["url"] = "https://excluded.invalid/S1"
        self.assertFalse(self.check()["source_ids"])

    def test_bad_inputs_and_thin_data(self):
        for changes in (dict(views=True), dict(age_hours=0), dict(source_id="S4"),
                        dict(source_id="unknown"), dict(opted_out=1), dict(publish=True)):
            with patch.dict(self.job["posts"][0], changes), self.assertRaises(Stop):
                self.check()
        with patch.dict(self.job, destination="http://example.invalid"), self.assertRaises(Stop):
            self.check()
        del self.job["first_use"]
        self.assertTrue(self.check()["challenge"])
        self.job.clear()
        self.assertTrue(self.check()["challenge"])
