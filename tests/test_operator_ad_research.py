from unittest import TestCase
from unittest.mock import Mock, patch

from icarus import work
from icarus.evidence import Stop
from icarus.operators import perform
from icarus.session import Pending


class AdResearch(TestCase):
    def setUp(self):
        self.brief = dict(question="Which original approach should we test?",
                          as_of="2026-12-13T10:00:00Z", sources=[])
        self.data = dict(platform="Orbit feed", market="US", first_use="complete a first mix",
                         destination="https://mix.example/try", ads=[])
        self.add("north", "a", "plain offer", first="2026-01-01")
        self.add("north", "b")
        self.add("west", "c")

    def add(self, owner, family, angle="reveal the result", first="2026-12-01"):
        sid = "S" + str(len(self.data["ads"]) + 1)
        row = dict(source_id=sid, advertiser=owner, family=family, angle=angle,
                   first_seen=first, last_seen="2026-12-12")
        self.data["ads"].append(row)
        self.brief["sources"].append(dict(id=sid, claim=str(row), market="US",
                                          url="https://ads.example/" + sid))

    def check(self):
        return perform("ad_research", self.brief, self.data, Mock(side_effect=AssertionError))

    def test_repeat_beats_longest_span_not_assumed_profitable(self):
        out = self.check()
        self.assertFalse(out["challenge"])
        self.assertIn("reveal the result", out["finding"])
        self.assertIn("outcomes are unknown", out["finding"])
        self.assertEqual(out["source_ids"], ["S1", "S2", "S3"])
        report, plan = out["artifacts"]
        self.assertIn("S1 · plain offer · 345 elapsed days", report["body"])
        for item in ("S2, S3", "continuous delivery"):
            self.assertIn(item, report["body"])
        for item in (self.data["destination"], self.data["first_use"], "48 hours",
                     "original material", "approval", "Hold"):
            self.assertIn(item, plan["body"])
        self.data["ads"].reverse()
        self.assertEqual(out, self.check())

    def test_advertiser_aliases_or_relabelled_media_cannot_supply_a_second_vote(self):
        for field in ("advertiser_id","asset_id"):
            changes = {field:"same"}
            with patch.dict(self.data["ads"][1], changes), patch.dict(self.data["ads"][2], changes):
                self.assertTrue(self.check()["challenge"])
        self.assertFalse(self.check()["challenge"])

    def test_duplicate_owners_families_and_ambiguous_labels(self):
        for changes in (dict(advertiser=" NORTH "), dict(family="B")):
            with patch.dict(self.data["ads"][2], changes):
                self.assertTrue(self.check()["challenge"])
        with patch.dict(self.data["ads"][2], family="A"), self.assertRaises(Stop):
            self.check()
        self.add("south", "d", "plain offer")
        self.assertIn("equal support", self.check()["finding"])

    def test_shared_creative_has_one_vote_even_with_many_resellers(self):
        self.data["ads"][0]["angle"] = "reveal the result"
        self.data["ads"][2]["family"] = "a"
        self.add("east", "a")
        self.add("east", "a")
        out = self.check()
        self.assertIn("2 distinct advertisers", out["finding"])
        self.assertIn("S2, S4", out["artifacts"][0]["body"])

    def test_partial_and_old_data_leave_a_record_but_cannot_vote(self):
        for changes in (dict(first_seen=None), dict(last_seen=None),
                        dict(first_seen="2026-11-01", last_seen="2026-11-12")):
            with patch.dict(self.data["ads"][2], changes):
                out = self.check()
                self.assertTrue(out["challenge"])
                self.assertIn("S3", out["artifacts"][0]["body"])
        with patch.dict(self.brief["sources"][2], market="CA"):
            self.assertTrue(self.check()["challenge"])
        self.data["ads"].clear()
        self.assertTrue(self.check()["challenge"])

    def test_no_unsupported_fields_untrusted_dates_or_withheld_sources(self):
        for changes in (dict(first_seen="2026-12-13"), dict(last_seen="2027-01-01"),
                        dict(last_seen="not a date"), dict(advertiser=""), dict(family=None),
                        dict(source_id="S1"), dict(source_id="S99"), dict(roi=99), dict(publish=True)):
            with patch.dict(self.data["ads"][2], changes), self.assertRaises(Stop):
                self.check()
        with patch.dict(self.data, destination="http://example.org"), self.assertRaises(Stop):
            self.check()
        alias = self.brief["sources"][1]["url"] + "?utm_campaign=duplicate"
        with patch.dict(self.brief["sources"][2], url=alias), self.assertRaises(Stop):
            self.check()
        self.brief["sources"][2]["url"] = "https://excluded.invalid/S3"
        with self.assertRaises(Stop):
            self.check()

    def test_handoff_is_private_and_requires_trial_route_and_event(self):
        sources = [dict(url=s["url"], claim=s["claim"]) for s in self.brief["sources"]]
        spec = dict(goal="Try a first mix", sources=sources,
                    jobs=[dict(operator="ad_research", question="Find a test", data=self.data),
                          dict(operator="paid", question="Prepare a private variant", after=1)])
        ask = Mock(side_effect=Pending)
        rows = work.run_jobs(work.prepare(spec), self.brief["as_of"], ask)
        self.assertIsNone(rows[1])
        self.assertEqual(ask.call_count, 1)
        self.assertIn("reveal the result", ask.call_args.kwargs["payload"]["brief"]["deliverable"])
        for field in ("first_use", "destination"):
            saved = self.data.pop(field)
            rows = work.run_jobs(work.prepare(spec), self.brief["as_of"], ask)
            self.assertTrue(rows[0]["challenge"] and rows[1]["challenge"])
            self.data[field] = saved
        self.assertEqual(ask.call_count, 1)
