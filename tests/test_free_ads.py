"""Offline transfer cases for discovery, the production handoff and owned measurement."""
from copy import deepcopy
import json
from unittest import TestCase
from unittest.mock import Mock, patch

from icarus import work
from icarus.evidence import Stop
from icarus.free import ads


class AdLibrary(TestCase):
    def setUp(self):
        self.data = ads.demo()
        self.data.pop("owned")
        self.rows = self.data["archive"]["data"]
        self.review = self.data["review"]

    def test_fresh_pottery_search_comparison(self):
        # Target: lessons for coating pots. Retail listings are distractors.
        texts = ["Glaze pots in our studio class.", "Learn to glaze small pots.",
                 "Pick two pots to glaze.", "Glazing a pot in class.", "Learn to glaze a pot.",
                 "Apply a clear coating to a clay vessel.", "Glazed pots shipped today.",
                 "Glaze pots for sale.", "Pots to order.", "Learn to paint a wall."]
        wanted = {"1", "2", "3", "4", "5", "6"}
        rows = [dict(id=str(i), page_id=str(i), ad_creative_bodies=[s]) for i, s in enumerate(texts, 1)]
        case = dict(self.data, archive=dict(data=rows), query="glaze pots", review={})
        baseline = {r["id"] for r in rows if case["query"] in r["ad_creative_bodies"][0].casefold()}
        self.assertEqual((len(baseline & wanted), len(baseline)), (1, 2))
        for english, scores in ((False, (3, 4)), (True, (5, 7))):
            out = ads.run(dict(case, english=english))
            report = out["report"]["search"]
            self.assertEqual(report["literal_matches"], len(baseline))
            found = set(report["ranked_ids"])
            self.assertEqual((len(found & wanted), len(found)), scores)
            self.assertEqual(report["needs_review"], report["ranked_ids"])
            self.assertIsNone(out["brief"])

    def test_title_only_case_and_an_unverified_trial_route(self):
        self.data.update(query="cafe", english=False)
        for row in self.rows:
            row["ad_creative_link_titles"] = ["Café"]
        self.data.pop("destination")
        out = ads.run(self.data)
        self.assertEqual(out["report"]["search"]["literal_matches"], 0)
        self.assertEqual(len(out["report"]["search"]["ranked_ids"]), 3)
        self.assertIn("trial destination", out["report"]["creative_hold"])
        self.assertIsNone(out["brief"])

    def test_compared_ids_and_handoff_to_the_actual_production_validator(self):
        self.rows.extend([self.rows[0].copy(), dict(id="14", page_id="88"),
                          dict(id="15", page_id="89", ad_creative_bodies=["plan", "hikes"])])
        saved = deepcopy(self.data)
        out = ads.run(self.data)
        self.assertEqual(self.data, saved)
        self.assertNotIn("Plan hikes with a local map", json.dumps(out))
        report = out["report"]["search"]
        self.assertEqual((report["unique_ads"], report["duplicates"], report["textless"]), (5, 1, 1))
        self.assertEqual(set(report["sources"].values()), {"11", "12", "13"})
        self.assertEqual(report["literal_matches"], 1)
        pieces = dict(opening_a="Start with the route.", opening_b="Show the trailhead.",
                      shared_footage="Trace the same loop.", shared_invitation="Save your first route.",
                      measurement="Spend per first saved route.")
        ask = Mock(return_value=dict(finding="A fictional test.", challenge=False, work="Draft.",
                                     source_ids=["S1"], pieces=pieces))
        spec = work.prepare(out["brief"])
        self.assertEqual(spec["cash"], 0)
        research, concept = work.run_jobs(spec, self.data["as_of"], ask)
        self.assertEqual(research["finding"], out["report"]["ad_research"]["finding"])
        self.assertIn("outcomes are unknown", research["finding"])
        self.assertIn("show the finish", ask.call_args.kwargs["payload"]["assignment"]["deliverable"])
        self.assertEqual(ask.call_count, 1)
        self.assertIn("shared footage", concept["work"])
        pieces["opening_a"] = pieces["opening_b"]
        self.assertTrue(work.run_jobs(spec, self.data["as_of"], ask)[1]["challenge"])
        # The ordinary free-text handoff accepts the same duplicated pair.
        spec["jobs"][1]["data"].clear()
        ask.return_value = dict(finding="A fictional test.", challenge=False, source_ids=["S1"],
                                work="\n".join(f"{k} — {v}" for k, v in pieces.items()))
        self.assertFalse(work.run_jobs(spec, self.data["as_of"], ask)[1]["challenge"])

    def test_false_positives_aliases_delayed_review_and_stale_records(self):
        for change in (dict(market="UK"), dict(platform="Orbit stories"), dict(off_topic=True),
                       dict(first_seen="2026-11-01", last_seen="2026-11-13")):
            with patch.dict(self.review["13"], change, clear="off_topic" in change):
                out = ads.run(self.data)
                self.assertIsNone(out["brief"])
                self.assertIn("13", out["report"]["search"]["excluded"])
        for field in ("advertiser", "family"):
            with patch.dict(self.review["13"], {field: self.review["12"][field]}):
                self.assertIsNone(ads.run(self.data)["brief"])
        with patch.dict(self.rows[2], page_id="82"):
            self.assertIsNone(ads.run(self.data)["brief"])
        self.review.pop("11")
        self.assertIsNone(ads.run(self.data)["brief"])
        self.review["11"] = dict(off_topic=True)
        self.assertIsNotNone(ads.run(self.data)["brief"])
        # A brief saved earlier cannot bypass the specialist's age check.
        spec = work.prepare(ads.run(self.data)["brief"])
        rows = work.run_jobs(spec, "2027-02-04", Mock(side_effect=AssertionError))
        self.assertTrue(all(r["challenge"] for r in rows))

    def test_bad_inputs_do_not_supply_evidence(self):
        for change in (dict(url="https://archive.example/?id=99"), dict(url="https://[bad"),
                       dict(last_seen="2026-12-15"), dict(first_seen="2026-12-14"),
                       dict(url="https://archive.example/11")):
            with patch.dict(self.review["13"], change), self.assertRaises(Stop):
                ads.run(self.data)
        for change in (dict(ad_snapshot_url="https://archive.example/photo"),
                       dict(spend=500), dict(ad_creative_bodies="unstructured")):
            with patch.dict(self.rows[0], change), self.assertRaises(Stop):
                ads.run(self.data)
        self.rows.append(dict(self.rows[0], page_id="00"))
        with self.assertRaises(Stop):
            ads.run(self.data)


class Paid(TestCase):
    def test_independent_work_and_no_campaign_or_writer_access(self):
        case = ads.demo()
        out = ads.run(case)
        self.assertEqual([j["operator"] for j in out["brief"]["jobs"]],
                         ["ad_research", "ad_analysis", "paid"])
        case["review"] = {}
        out = ads.run(case)
        self.assertIn("creative_hold", out["report"])
        self.assertNotIn("sources", out["brief"])
        spec = work.prepare(out["brief"])
        paid, = work.run_jobs(spec, case["as_of"], Mock(side_effect=AssertionError))
        self.assertEqual(paid["finding"], out["report"]["paid"]["finding"])
        self.assertIn("USD 13.33", paid["finding"])
        self.assertNotIn("ads_insights", json.dumps(out))

    def test_fresh_matched_totals_reveal_different_costs(self):
        case = ads.demo()
        own = case["owned"]
        for after, expected in (({"A": (15, 9), "B": (5, 0)}, "USD 6.67"),
                                ({"A": (5, 5), "B": (15, 4)}, "USD 2.22")):
            for row in own["ads_insights"]:
                day, key = row["date_start"], row["ad_id"]
                rates = {"A": (5, 4), "B": (15, 3)} if day < "2026-12-07" else after
                row["spend"], own["starts"][key][day] = rates[key]
            out = ads.run(dict(goal=case["goal"], as_of=case["as_of"],
                               first_use=case["first_use"], owned=own))
            result = out["report"]["paid"]["finding"]
            self.assertIn("from USD 2.86 to USD 2.22", result)
            self.assertIn("At prior shares it would be " + expected, result)

    def test_incomplete_or_misaligned_evidence_is_rejected(self):
        case = ads.demo()
        own = case["owned"]
        rows = own["ads_insights"]
        for change in (dict(complete=False), dict(comparable=1), dict(currency="EUR"),
                       dict(ads_insights=rows[:-1]), dict(ads_insights=rows+rows[:1]),
                       dict(starts={"A": own["starts"]["A"]})):
            with patch.dict(own, change), self.assertRaises(Stop):
                ads.run(case)
        for change in (dict(spend=1.001), dict(date_stop="2026-12-01"), dict(ad_id="missing")):
            with patch.dict(rows[0], change), self.assertRaises(Stop):
                ads.run(case)
        for n in (None, -1, True):
            with patch.dict(own["starts"]["A"], {"2026-11-30": n}), self.assertRaises(Stop):
                ads.run(case)
