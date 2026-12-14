"""Attempt private handoffs through the real assignment and editor boundaries."""
from hashlib import sha256
from pathlib import Path
import unittest
from unittest.mock import patch

from icarus import learning, methods, work
from icarus.continuous import audition
from icarus.evidence import Stop, read
from icarus.free import ads, store


EXAMPLES = Path(__file__).resolve().parents[1]/"examples"
TEXT = "A distinctive example of a method under consideration."
PIN = sha256(TEXT.encode()).hexdigest()


class Paired(unittest.TestCase):
    def setUp(self):
        self.record = dict(id=PIN, tracks=list(learning.menu()))
        loader = patch.object(audition.catalog, "text_for", return_value=TEXT)
        self.addCleanup(loader.stop)
        self.load = loader.start()

    def run_case(self, track, filename, replies=None):
        return audition.packets(track, self.record, {}, PIN, read(EXAMPLES/filename),
                                as_of="2026-12-13", replies=replies)

    def test_exact_approval_and_version_before_any_draft(self):
        for invalid in (True, "", PIN[:8], "f"*64, None):
            with self.assertRaises(Stop):
                audition.packets("social", self.record, {}, invalid, {})
        with self.assertRaises(Stop):
            audition.packets("social", dict(self.record, tracks=["reddit"]), {}, PIN, {})
        self.load.assert_not_called()
        self.load.return_value = "changed"
        with self.assertRaises(Stop):
            self.run_case("reddit", "rooms.json")

    def test_direct_jobs_isolated_with_identical_evidence(self):
        for track in methods.ROLES:
            report = self.run_case(track, "desk-trial.json")
            plain, = report["plain"]["requests"]
            guide, = report["guided"]["requests"]
            self.assertEqual(guide["stage"], track+"_specialist")
            self.assertEqual(guide["payload"].pop("method_documents"), [TEXT])
            self.assertEqual(plain["payload"], guide["payload"])
            self.assertNotIn("method_documents", plain["payload"])
            self.assertNotIn(TEXT, guide["instructions"])
            self.assertEqual(plain["schema"], guide["schema"])
            self.assertNotEqual(plain["binding"], guide["binding"])

    def test_all_track_boundaries_and_no_contamination(self):
        self.assertEqual(set(learning.menu()), methods.DETERMINISTIC | set(audition._STAGES))
        for track, fixture in (("social", "placements.json"), ("paid", "brief.json"),
                               ("creators", "brief.json")):
            report = self.run_case(track, fixture)
            self.assertTrue(report["plain"]["requests"])
            for req in report["guided"]["requests"]:
                self.assertEqual(req["payload"]["method_documents"], [TEXT])
            self.assertNotIn(TEXT, str(report["plain"]))
        for track, module in (("ad_research", ads), ("store_check", store)):
            spec = module.run(module.demo())["brief"]
            report = audition.packets(track, self.record, {}, PIN, spec, as_of="2026-12-13")
            self.assertFalse(report["checked"][0]["challenge"])
            self.assertNotIn("guided", report)

    def test_never_add_to_other_stages_or_stack_references(self):
        ask = audition.guided(lambda **kw: kw, "social", self.record, {}, PIN)
        for stage in ("social_review", "research", "operate", "creator_review", "paid_campaign"):
            self.assertNotIn(TEXT, str(ask(stage, "A task", {}, {})))
        with self.assertRaises(Stop):
            ask("social_draft", "A task", dict(method_documents=["older"]), {})

    def test_room_permissions_and_editor_survive_replay(self):
        tape = read(EXAMPLES/"rooms-answers.json")["recorded"]
        for track in ("reddit", "discord"):
            report = self.run_case(track, "rooms.json")
            replies = []
            for stage in ("community_"+track, "community_"+track+"_review"):
                for arm in ("plain", "guided"):
                    req, = report[arm]["requests"]
                    self.assertEqual(req["stage"], stage)
                    self.assertEqual(TEXT in str(req), arm == "guided" and not stage.endswith("review"))
                    self.assertTrue(report[arm]["results"][1]["challenge"])
                    replies.append(dict(binding=req["binding"], output=tape[stage][0]))
                report = self.run_case(track, "rooms.json", replies)
            self.assertEqual(report["plain"], report["guided"])
            self.assertFalse(report["plain"]["results"][0]["challenge"])
            self.assertNotIn(TEXT, str(report))
            for malformed in (replies*2, [dict(replies[0], binding="stale")]):
                with self.assertRaises(Stop):
                    self.run_case(track, "rooms.json", malformed)

    def test_calculations_run_once_and_never_claim_a_guide_effect(self):
        for track, filename in [("seo", "discovery.json"), ("patterns", "discovery.json"),
                                ("paid", "paid-mix.json")]:
            with patch.object(work, "run_jobs", wraps=work.run_jobs) as run:
                report = self.run_case(track, filename)
            run.assert_called_once()
            self.assertNotIn("guided", report)
            self.assertEqual(report["reference"], TEXT)
            result, = report["checked"]
            self.assertEqual(result["operator"], track)
            self.assertFalse(result["challenge"])
            self.assertNotIn(TEXT, str(result))
        held = audition.packets("reddit", self.record, {}, PIN, read(EXAMPLES/"rooms.json"),
                                as_of="2026-12-15")
        self.assertTrue(all(r["challenge"] for r in held["checked"]))
        self.assertNotIn(TEXT, str(held))

    def test_handoff_exposes_the_reading_only_to_the_selected_writer(self):
        prepared = work.prepare(dict(goal="Music trial", jobs=[
            dict(operator="listening", question="What did we hear?", writer="generalist"),
            dict(operator="partnerships", question="Who can help?", writer="generalist", after=1),
        ]))

        def host(stage, payload, **_):
            if stage == "listening_specialist":
                self.assertEqual(payload["method_documents"], [TEXT])
                body = "Study independent requests."
            else:
                self.assertEqual(stage, "partnerships_specialist")
                self.assertIn("Study independent requests.", str(payload))
                self.assertNotIn(TEXT, str(payload))
                body = "Talk to music schools."
            return dict(work=body, finding="Limited data.", source_ids=[], challenge=False)

        wrapped = audition.guided(host, "listening", self.record, {}, PIN)
        result = work.run_jobs(prepared, "2026-12-13", wrapped)
        self.assertTrue(all(not row["challenge"] for row in result))
        self.assertIn("Talk to music schools.", str(result[1]))
        self.assertNotIn(TEXT, str(result))
