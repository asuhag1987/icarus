"""Fictional exports only. None of the held-out observations go to the workers."""
from copy import deepcopy
import json
from unittest import TestCase

from icarus import work
from icarus.evidence import Stop
from icarus.free.talent import demo, run


def saved(topic, pair):
    data = dict(goal="Compare audiences for a fictional tutorial.", topics=[topic], entries=[],
                since="20260701", through="20260731", exclude=[], status={})
    for channel, (followers, views, reactions) in zip(("a", "b"), pair):
        for i, (count, likes) in enumerate(zip(views, reactions)):
            key = channel + str(i)
            data["entries"].append(dict(id=key, channel_id=channel, availability="public", upload_date=f"2026070{i+1}",
                                        title=topic if count is not None else "Weekend notes",
                                        view_count=35 if count is None else count,
                                        channel_follower_count=followers, like_count=likes, comment_count=0))
            data["status"][key] = "organic"
    return data


class Talent(TestCase):
    def test_fresh_ten_post_holdouts(self):
        # Two channels per product. None denotes an off-topic post in the observed window.
        cases = [
            saved("flat repair", [(70, [10, 0, 12, None], [3, 0, 3, 4]),
                                  (1200, [500, None, None, None], [130, 4, 4, 4])]),
            saved("bread proof", [(900, [110, None, 65, None], [12, 4, 12, 4]),
                                  (200, [200, 180, 205, None], [2, 2, 2, 4])]),
            saved("seam finish", [(3500, [400, 300, None, None], [18, 22, 4, 4]),
                                  (190, [75, 68, 83, None], [3, 3, 3, 4])])]
        reports = [run(case)["report"] for case in cases]
        # Original InfluenceX scoreCreator at 97d3bcc, on one matched topic and these reactions.
        self.assertEqual([v["discovery_score"] for r in reports for v in r["channels"].values()],
                         [26, 37, 31, 26, 33, 28])
        future_hits = [{"S1":6, "S2":2}, {"S1":3, "S2":7}, {"S1":5, "S2":3}]
        scores = {}
        for method in ("repeated_topic", "median_views", "followers", "influencex"):
            picks = [r["comparison"][method] for r in reports]
            self.assertTrue(all(len(p) == 1 for p in picks))
            scores[method] = sum(hits[pick[0]] for hits, pick in zip(future_hits, picks))
        self.assertEqual(scores, dict(repeated_topic=16, median_views=14, followers=10, influencex=10))

    def test_real_specialists_with_scripted_answers(self):
        data = demo()
        result = run(data)
        self.assertEqual(result, json.loads(json.dumps(result, allow_nan=False)))
        self.assertEqual(result["report"]["posts"], dict(unknown=2, paid=2, off_topic=2, matched=4))
        self.assertEqual(result["report"]["channels"]["S3"]["off_topic_rows"], [7, 8])
        self.assertEqual(result["report"]["comparison"]["cheapest_asset"], ["S3"])
        self.assertEqual(result["report"]["comparison"]["cheapest_placement"], ["S1"])
        spec = work.prepare(result["brief"])

        def answer(stage, payload, **_):
            if stage == "creator_review":
                row, = payload["candidates"]
                self.assertEqual(row["views"], [510, 0, 600])
                self.assertEqual((row["quote_usd"], row["scenario_usd_per_1k"]), (80, "156.86"))
                self.assertIn("35 production + 40 placement + 5 rights", row["rights"])
                return dict(pick="S1", evidence="paper template", reason="A repeated demonstration.",
                            inquiry="Could you try the planner?", creator_brief="Show one cut.",
                            invitation="Sponsored. Try one cut.", test="Count new plans after one day.")
            if stage == "partnerships_review":
                return {k:dict(score=95-i*10, safe=True, reason="Rehearsal")
                        for i, k in enumerate(payload["drafts"])}
            ids = [s["id"] for s in payload["sources"]]
            if stage == "creator_scout_specialist":
                self.assertEqual(ids, ["S1", "S3"])
                self.assertIn("median 510 views over 3 posts", payload["gaps"])
                self.assertIn("fee reviewed separately", payload["gaps"])
                self.assertNotIn("fee unknown", payload["gaps"])
                self.assertIn("Highest repeat share", payload["gaps"])
                self.assertIn("quote USD 80", payload["sources"][0]["claim"])
            else:
                self.assertEqual((stage, ids), ("partnerships_specialist", ["S2"]))
                self.assertIn("120 to 170", payload["gaps"])
            return dict(finding="Private trial.", challenge=False, work="Use one template.", source_ids=ids)

        results = work.run_jobs(spec, "2026-10-01", answer)
        self.assertEqual([(r["operator"], r["challenge"]) for r in results],
                         [("creator_scout", False), ("creators", True), ("partnerships", False)])
        self.assertIn("public business route", results[1]["work"])

    def test_status_aliases_and_syndication_precede_search(self):
        data = demo()
        data["exclude"] = ["old_alias"]
        data["profiles"]["shed"]["aliases"] = ["old_alias"]
        data["profiles"]["shed"]["observation"] = "withheld"
        data["entries"].append(deepcopy(data["entries"][0]))
        data["originals"] = {"drawer0":"same", "shed2":"same", "drawer2":"drawer3"}
        data["entries"][1].update(title="Local only", tags=["Build a", "jig"], description="discard",
                                  url="unreviewed", uploader="withheld")
        self.assertEqual(run(data)["report"]["channels"], {})
        data["entries"][1]["tags"].append("Build-a-jig")
        result = run(data)
        self.assertEqual(result["report"]["posts"], dict(duplicate=1, excluded=5, shared_media=3,
                                                        matched=1, off_topic=0, unknown=1))
        self.assertEqual(result["report"]["channels"]["S1"]["median_views"], 0)
        self.assertIsNone(result["report"]["channels"]["S1"]["scenario_usd_per_1k"])
        for text in ("withheld", "unreviewed", "discard", "drawer", "Local only"):
            self.assertNotIn(text, str(result))
        data["profiles"]["drawer"]["opted_out"] = True
        self.assertIsNone(run(data)["brief"])

    def test_deal_changes_and_unknown_measurements(self):
        for changes, reason in ((dict(distribution=False), "asset only"), (dict(distribution=None), "distribution unknown"),
                                (dict(quoted_uses=[]), "missing usage terms"), (dict(rights_usd=None), "incomplete price"),
                                (dict(placement_usd=50.01), "over cap")):
            data = demo()
            data["profiles"]["drawer"]["quote"].update(changes)
            result = run(data)
            self.assertEqual(result["report"]["channels"]["S1"]["placement"], reason)
            self.assertEqual(result["report"]["comparison"]["cheapest_placement"], [])
            self.assertEqual([j["operator"] for j in result["brief"]["jobs"]], ["creator_scout", "partnerships"])
        data = demo()
        data["entries"][1].update(view_count=None, comment_count=None)
        first = run(data)["report"]["channels"]["S1"]
        for field in ("median_views", "discovery_score", "scenario_usd_per_1k"):
            self.assertIsNone(first[field])

    def test_partner_only_and_updated_access(self):
        data = dict(goal="Compare fictional rowing clubs.", exclude=[], profiles={
            "a":dict(partner=dict(members=2200, matched=2190, existing=2170, access=True, exclusive=False)),
            "b":dict(partner=dict(members=400, matched=350, existing=100, access=True, exclusive=False))})
        result = run(data)
        self.assertEqual(work.prepare(result["brief"])["jobs"][0]["operator"], "partnerships")
        self.assertEqual(result["report"]["comparison"]["members"], ["P1"])
        self.assertEqual(result["report"]["comparison"]["known_nonusers"], ["P2"])
        self.assertEqual(result["report"]["partners"]["P2"]["possible_nonusers"], [250, 300])
        data["profiles"]["b"]["partner"]["access"] = None
        data["profiles"]["a"]["partner"]["exclusive"] = True
        self.assertIsNone(run(data)["brief"])

    def test_undated_private_stale_and_unverified(self):
        data = demo()
        data["profiles"] = {}
        data["entries"][0]["upload_date"] = "20260229"
        with self.assertRaises(Stop):
            run(data)
        data["entries"][0]["upload_date"] = "20260831"
        data["entries"][1]["availability"] = "private"
        data["status"] = dict(drawer0="organic", drawer1="organic")
        self.assertIsNone(run(data)["brief"])
        data["status"]["drawer2"] = "organic"
        scout, = work.prepare(run(data)["brief"])["jobs"]
        self.assertEqual(scout["operator"], "creator_scout")

    def test_public_availability_and_repetition_are_separate(self):
        data = saved("wave stitch", [(5, [2, 8], [1, 2]), (8, [10, 3], [2, 1])])
        self.assertEqual(run(data)["report"]["comparison"]["repeated_topic"], ["S1", "S2"])
        for row in data["entries"]:
            del row["availability"]
        self.assertIsNone(run(data)["brief"])
        data["entries"][0]["availability"] = "public"
        result = run(data)
        self.assertEqual(result["report"]["comparison"]["repeated_topic"], [])
        self.assertEqual(result["report"]["posts"]["excluded"], 3)
        self.assertEqual(result["report"]["channels"]["S1"]["matched_rows"], [1])

    def test_bad_inputs_and_collisions(self):
        for mutation in (lambda d:d["entries"].append(dict(d["entries"][0], view_count=8)),
                         lambda d:d["profiles"]["drawer"].update(aliases=["shed"]),
                         lambda d:d["profiles"]["drawer"]["partner"].update(matched=10),
                         lambda d:d["profiles"]["drawer"]["quote"].update(asset_usd=3.601),
                         lambda d:d["entries"][0].update(view_count=True),
                         lambda d:d.update(required_uses=["advertising"]),
                         lambda d:d.update(exclude=None)):
            data = demo()
            mutation(data)
            with self.assertRaises(Stop):
                run(data)
