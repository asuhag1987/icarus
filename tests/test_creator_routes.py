"""Fictional talent reviewed offline, with scripted replies at the model boundary."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from icarus import free, work
from icarus.evidence import Stop, read
from icarus.free.talent import run


def batch(route):
    quote = dict(distribution=False, asset_usd=28, rights_usd=7, quoted_uses=["paid_reuse"])
    if route == "dedicated":
        quote.update(dedicated_account=True, placement_usd=15)
    return dict(goal="Help travelers try a fictional pronunciation tool.", route=route,
                cap_usd=50, required_uses=["paid_reuse"], exclude=["oldalias"], profiles={
                    "kitchen":dict(observation="A comic pause reveals a collapsed cake.", quote=quote),
                    "mountain":dict(observation="The revision makes a climb feel effortless."),
                    "private":dict(observation="Withheld sample", opted_out=True, quote=quote),
                    "retired":dict(aliases=["oldalias"], observation="Withheld alias", quote=quote)})


class CreatorRoutes(TestCase):
    def test_private_handoff_with_and_without_posting(self):
        for route, total in (("production", 35), ("dedicated", 50)):
            with self.subTest(route=route), TemporaryDirectory() as folder:
                path, jobs = free.build("talent", batch(route), root=Path(folder))
                self.assertEqual(jobs, ["creator_scout", "creators"])
                spec = work.prepare(read(path/"brief.json"))
                report = read(path/"report.json")["report"]
                self.assertEqual(report["comparison"]["cheapest_"+route], ["S1"])
                self.assertEqual(report["comparison"]["cheapest_placement"], [])
                self.assertEqual(report["portfolios"]["S2"]["review"], "no quote")
                for text in ("kitchen", "mountain", "oldalias", "Withheld"):
                    self.assertNotIn(text, str([spec, report]))

                def answer(stage, payload, **_):
                    if stage == "creator_scout_specialist":
                        ids = [s["id"] for s in payload["sources"]]
                        self.assertEqual(ids, ["S1", "S2"])
                        self.assertIn("comic pause", payload["sources"][0]["claim"])
                        return dict(finding="Strong timing.", challenge=False,
                                    work="Compare two rough cuts.", source_ids=ids)
                    self.assertEqual(stage, "creator_review")
                    self.assertEqual(payload["route"], route)
                    candidate, = payload["candidates"]
                    self.assertEqual(candidate["quote_usd"], total)
                    self.assertIn("28 production", candidate["rights"])
                    self.assertIn("7 rights", candidate["rights"])
                    self.assertFalse(candidate["distribution"])
                    self.assertFalse({"views", "median_views", "scenario_usd_per_1k",
                                      "discovery_score"} & candidate.keys())
                    return dict(pick="S1", evidence="comic pause", reason="Strong timing.",
                                inquiry="Could we explore a travel short?",
                                creator_brief="Capture the moment a stranger understands you.",
                                invitation="Practice a phrase." if route == "dedicated" else "",
                                test="Review the revision tomorrow.")

                _, deal = work.run_jobs(spec, "2026-12-14", answer)
                self.assertTrue(deal["challenge"])
                self.assertIn("public business route", deal["work"])
                self.assertIn("No offer or contact authorised", deal["work"])
                artifacts = {a["title"]:a["body"] for a in deal["artifacts"]}
                self.assertNotIn("per 1k", str(artifacts))
                self.assertIn("No rights have been granted", artifacts["Creator brief"])
                if route == "production":
                    self.assertNotIn("Audience invitation", artifacts)
                    self.assertIn("no reach", artifacts["Private test plan"])
                else:
                    self.assertIn("15 dedicated posting", artifacts["Creator brief"])
                    self.assertIn("affiliation in the profile and every post", artifacts["Creator brief"])
                    self.assertEqual(artifacts["Audience invitation"], "Sponsored. Practice a phrase.")

    def test_off_topic_portfolio_and_missing_review(self):
        data = batch("production")
        data.update(since="20261201", through="20261210", status={"cake":"organic"},
                    topics=["pronunciation"], entries=[
                        dict(channel_id="kitchen", id="cake", upload_date="20261204",
                             availability="public", title="Desserts", view_count=800000)])
        data["profiles"]["no_review"] = dict(quote=data["profiles"]["kitchen"]["quote"])
        self.assertIsNone(run(dict(data, route="placement"))["brief"])
        self.assertEqual(run(data), run(batch("production")))

    def test_scope_change_or_missing_terms_keeps_only_scouting(self):
        for route, change, reason in (
            ("production", dict(distribution=True), "creator placement"),
            ("production", dict(placement_usd=5), "unexpected posting fee"),
            ("production", dict(quoted_uses=["repost"]), "missing usage terms"),
            ("production", dict(rights_usd=None), "incomplete price"),
            ("dedicated", dict(dedicated_account=False), "asset only"),
            ("dedicated", dict(placement_usd=None), "incomplete price"),
            ("dedicated", dict(placement_usd=15.01), "over cap")):
            data = batch(route)
            data["profiles"]["kitchen"]["quote"].update(change)
            result = run(data)
            self.assertEqual(result["report"]["portfolios"]["S1"]["review"], reason)
            self.assertEqual([j["operator"] for j in result["brief"]["jobs"]], ["creator_scout"])
            self.assertEqual(result["brief"]["cash"], 0)

    def test_direct_jobs_reject_scope_mix_and_suppress_unrelated_history(self):
        spec = run(batch("production"))["brief"]
        spec["jobs"] = spec["jobs"][1:]
        rows = spec["jobs"][0]["data"]["candidates"]
        rows[0].update(contact="Business desk", views=[10**9], likes=100, comments=20, tags=["food"])
        rows.append(dict(name="Other", source_id="S2", distribution=True, quoted_uses=["paid_reuse"]))

        def decline(payload, **_):
            candidate, = payload["candidates"]
            self.assertEqual(candidate["source_id"], "S1")
            self.assertFalse({"contact", "views", "likes", "comments", "tags"} & candidate.keys())
            self.assertNotIn("Business desk", str(payload))
            return dict(pick="", evidence="", reason="Need another work sample.",
                        inquiry="", creator_brief="", invitation="", test="")

        deal, = work.run_jobs(work.prepare(spec), "2026-12-14", decline)
        self.assertEqual(deal["finding"], "Need another work sample.")
        self.assertEqual(deal["artifacts"], [])

    def test_invalid_input(self):
        for change in (dict(dedicated_account=1), dict(distribution=True)):
            data = batch("dedicated")
            data["profiles"]["kitchen"]["quote"].update(change)
            with self.assertRaises(Stop):
                run(data)
        with self.assertRaises(Stop):
            run(batch("any"))
        data = batch("production")
        data["profiles"]["kitchen"]["observation"] = "PRIVATE@example.org"
        with self.assertRaises(Stop):
            run(data)
