"""Offline export intake, outcome checks and synthetic host playback."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from icarus import work
from icarus.evidence import Stop, encode
from icarus.free.community import demo, run


class ExportCheck(TestCase):
    def test_search_methods_on_fictional_requests(self):
        data = demo()
        with patch("socket.socket", side_effect=AssertionError):
            result = run(data)
        report = result["report"]
        self.assertEqual(run(data), result)
        matches = report["search"]
        expected = {"R1.1", "R1.3", "R2.1", "R2.2", "R2.4"}
        for method, correct, total in [("literal", 1, 2), ("exact", 3, 4), ("porter", 4, 6)]:
            self.assertEqual(len(expected.intersection(matches[method])), correct)
            self.assertEqual(len(matches[method]), total)
        self.assertIn("3 distinct evidence groups in 4 items", report["listening"][0])
        self.assertNotIn("rock strata", encode(result))
        self.assertNotIn("paper map dry", encode(result))
        for sid, ref in report["origins"].items():
            url = result["brief"]["sources"][int(sid[1:])-1]["url"]
            self.assertTrue(url.endswith("/"+ref.split(".")[-1].lstrip("P")))

    def test_counterexample_on_another_product(self):
        data = demo()
        data.pop("snapshots")
        data.pop("search")
        data.update(goal="Fictional drawing aid for a printing press.", query="press plate")
        room, = data["rooms"] = data["rooms"][:1]
        room.pop("placement")
        room["venue"] = "r/FictionalPress"
        posts = room["export"]["data"]["children"]
        posts[0]["data"].update(title="How can I align a press plate?", selftext="")
        posts[1]["data"].update(title="A button was pressed on my hot plate.")
        posts[2]["data"].update(title="Printing help", selftext="How do I fit the plate into this press?")
        for row in room["review"].values():
            row["theme"] = "alignment"
        result = run(data)
        matches = result["report"]["search"]
        self.assertEqual(set(matches["literal"]), {"R1.1"})
        self.assertEqual(set(matches["exact"]), {"R1.1", "R1.3"})
        self.assertEqual(set(matches["porter"]), {"R1.1", "R1.2", "R1.3"})
        self.assertEqual(matches["selected"], "exact")
        self.assertEqual([j["operator"] for j in result["brief"]["jobs"]], ["listening"])

    def test_handoff_to_all_four_specialists(self):
        data = demo()
        result = run(data)
        spec = work.prepare(result["brief"])
        self.assertEqual([j["operator"] for j in spec["jobs"]],
                         ["listening", "community", "community", "patterns", "social"])

        def recorded(stage, payload, **_):
            if stage == "listening_specialist":
                self.assertEqual(len(payload["sources"]), 4)
                self.assertIn("3 distinct", payload["gaps"])
                return dict(work="Check another week for trouble locating the legend.",
                            finding="One request was repeated.", challenge=False, source_ids=["S1"])
            if stage.endswith("_review"):
                return dict(approved=True, reason="Fictional example matches the evidence.")
            if stage in ("community_reddit", "community_discord"):
                place = payload["placement"]
                self.assertEqual(len(payload["evidence"]), 2)
                body = "Mark the legend, then fold toward it. I built PocketFold"
                if place["links"]:
                    body += " " + place["destination"]
                return dict(allowed=True, title="Find the map key" if place["links"] else "",
                            body=body, rule_quote=payload["evidence"][0]["claim"],
                            reason="A folding exercise for hikers.", check="Check participation separately.")
            self.assertEqual(stage, "social_draft")
            self.assertIn("unfold first", payload["brief"]["deliverable"])
            return dict(post="Pick a map size to draw a guide. Try the profile link.",
                        platform="YouTube Shorts", path="Profile link " + payload["destination"],
                        asset="0–3s unfold, 3–7s show the fold lines.", timing="Check profile access.",
                        source_ids=[spec["jobs"][3]["data"]["posts"][-1]["source_id"]])

        results = work.run_jobs(spec, data["as_of"], recorded)
        self.assertFalse(any(r["challenge"] for r in results))
        self.assertEqual(results[3], result["report"]["patterns"])
        self.assertNotIn("https:", results[2]["artifacts"][0]["body"])

    def test_recheck_removal_stale_rules_pending_and_no_permission(self):
        for field, value, reason in [("prior_status", "removed", "Do not repost"),
                                     ("prior_status", "filtered", "queue"),
                                     ("promotion", False, "promotion"),
                                     ("checked_on", "2026-12-10", "review date"),
                                     ("eligible", None, "eligible")]:
            data = demo()
            data["rooms"][0]["placement"][field] = value
            result = run(data)
            self.assertNotIn("reddit", [j["operator"] for j in result["brief"]["jobs"]])
            self.assertIn(reason, result["report"]["rooms"][0]["status"])
            self.assertNotIn("Disclosed makers", encode(result))
        later = work.prepare(run(demo())["brief"])
        later["jobs"] = later["jobs"][1:3]
        held = work.run_jobs(later, "2026-12-15", lambda **_: self.fail("Stale room reached drafting"))
        self.assertTrue(all(row["challenge"] for row in held))

    def test_withhold_transitive_origins_and_accounts_before_search(self):
        data = demo()
        data["rooms"][0]["review"]["1"]["status"] = "withdrawn"
        data["rooms"][1]["review"]["2"]["voice"] = "v9"
        data["rooms"][0]["export"]["data"]["children"][0]["data"]["created_utc"] = 10
        result = run(data)
        self.assertNotIn("legend stays", encode(result))
        self.assertNotIn("clips.example", encode(result))
        self.assertEqual(result["report"]["held_snapshots"], {"excluded": 7})
        data = demo()
        data["snapshots"][0].update(account="v1", opted_out=True)
        self.assertNotIn("legend stays", encode(run(data)))
        data = demo()
        data["rooms"][0]["export"]["data"]["children"][0]["data"]["selftext"] = "[removed]"
        self.assertNotIn("legend stays", encode(run(data)))

    def test_no_hand_off_for_unreviewed_stale_and_future_messages(self):
        data = demo()
        data.pop("snapshots")
        data["as_of"] = "2026-12-13"
        data["max_age_days"] = 0
        for entry in data["rooms"][0]["review"].values():
            entry["status"] = "unreviewed"
        msgs = data["rooms"][1]["export"]["messages"]
        msgs[0]["timestamp"] = "2026-12-13T23:15:00-03:00"
        msgs[1]["timestamp"] = "2026-12-13T01:00:00+03:00"
        result = run(data)
        self.assertIsNone(result["brief"])
        self.assertEqual(result["report"]["search"]["review"]["unreviewed"], 3)
        data["query"] = "brass compass"
        self.assertIsNone(run(data)["brief"])

    def test_google_reviews_link_to_discussions_without_reviewer_details(self):
        data = demo()
        data.pop("snapshots")
        review = dict(reviewId="local-key", comment="How do I fold a trail map so the legend stays outside?",
                      updateTime="2026-12-13T10:25:20Z")
        item = dict(voice="v10", origin="o10", status="open", theme="fold lines",
                    url="https://reviews.example/r/10")
        google = dict(platform="google", export=dict(reviews=[review]), review={"local-key": item})
        data["rooms"].append(google)
        result = run(data)
        self.assertIn("3 distinct evidence groups in 5 items", result["report"]["listening"][0])
        self.assertNotIn("local-key", encode(result))
        self.assertIn("Google review updated 2026-12-13", encode(result))
        self.assertEqual(len(result["brief"]["jobs"]), 3)
        data["exclude"].append("v10")
        self.assertNotIn("legend stays", encode(run(data)))
        data["exclude"].pop()
        data["rooms"] = [google]
        self.assertEqual([j["operator"] for j in run(data)["brief"]["jobs"]], ["listening"])
        with self.assertRaises(Stop):
            run(dict(data, rooms=[dict(google, placement={})]))
        review["reviewer"] = {"displayName": "Fictional User"}
        with self.assertRaises(Stop):
            run(data)

    def test_exclusions_apply_to_rules_and_destinations_and_server_must_match(self):
        for field in ("rules", "destination"):
            data = demo()
            room = data["rooms"][0]
            url = room["review"]["4"]["url"] + "/"
            if field == "rules":
                room["placement"]["rules"]["url"] = url
            else:
                data["destination"] = url
            with self.assertRaises(Stop):
                run(data)
        data = demo()
        data["rooms"][0]["review"]["4"]["url"] = "https://old.reddit.com/r/FictionalMapClub/comments/abc/update/"
        data["destination"] = "https://www.reddit.com/r/fictionalmapclub/comments/abc/"
        with self.assertRaises(Stop):
            run(data)
        data = demo()
        room = data["rooms"][1]
        room["review"]["1"]["url"] = "https://discord.com/channels/1/2/3"
        room["placement"]["rules"]["url"] = "https://discord.com/channels/8/2/3"
        with self.assertRaises(Stop):
            run(data)
        room["placement"]["rules"]["url"] = "https://discord.com/channels/1/4/5"
        self.assertIn("discord", [j["operator"] for j in run(data)["brief"]["jobs"]])

    def test_compare_most_views_and_repeats_on_future_batches(self):
        data = demo()
        data.pop("rooms")
        report = run(data)["report"]
        self.assertEqual(report["most_views"]["format"], "story")
        self.assertIn("unfold first · repeat", report["patterns"]["finding"])
        # Reveal one corroboration and one reversal to the test only.
        for label, values in [("unfold first", [40, 50, 60, 55, 60, 45, 130, 120]),
                              ("story", [40, 50, 60, 55, 130, 120, 60, 45])]:
            batch = deepcopy(data)
            snapshots = batch["snapshots"]
            snapshots.insert(4, dict(snapshots[4], asset_id="a8", url="https://clips.example/8"))
            batch["as_of"] = "2026-12-21"
            for i, (row, views) in enumerate(zip(snapshots, values)):
                row.update(views=views, published="2026-12-17", asset_id=f"new{i}",
                           url=f"https://clips.example/next/{i}")
            self.assertIn(label+" · repeat", run(batch)["report"]["patterns"]["finding"])

    def test_hold_reuploads_paid_and_unknown_delivery(self):
        for field, value in (("asset_id", "a6"), ("paid", True), ("paid", None),
                             ("age_hours", 24), ("published", "2026-12-14")):
            data = demo()
            data.pop("rooms")
            data["snapshots"][-1][field] = value
            result = run(data)
            self.assertIsNone(result["brief"])
            self.assertTrue(result["report"]["patterns"]["challenge"])
        data = demo()
        data.pop("owned_platform")
        self.assertEqual(run(data)["brief"]["jobs"][-1]["operator"], "patterns")

    def test_refuse_raw_identity_fields_credentials_and_unapproved_input(self):
        for field, value in (("approved", 1), ("exclude", None), ("exclude", ["name"]),
                             ("first_use", "DM @member"), ("query", "bearer abcdefghijk"),
                             ("destination", "https://example.org/?token=hidden")):
            with self.assertRaises(Stop):
                run(dict(demo(), **{field:value}))
        data = demo()
        data["rooms"][1]["export"]["messages"][0]["author"] = {"name":"fictional"}
        with self.assertRaises(Stop):
            run(data)
        data = demo()
        data["rooms"][0]["review"]["1"]["url"] = "https://www.reddit.com/r/Elsewhere/comments/p/"
        with self.assertRaises(Stop):
            run(data)
