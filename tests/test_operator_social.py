from unittest import TestCase
from unittest.mock import Mock

from icarus.evidence import Stop
from icarus.operators import perform, social


class Social(TestCase):
    def setUp(self):
        self.url = "https://example.invalid/try"
        self.brief = dict(goal="Help people name constellations", question="Invite a first look",
                          deliverable="One short post", remaining=dict(cash=0, minutes=12),
                          as_of="2026-12-13", sources=[dict(id="S1", claim="Demo identifies Orion.",
                                                           url="https://example.invalid/demo")])
        self.data = dict(platform="Observatory feed", destination=self.url)
        self.draft = dict(post="Which three stars form Orion’s belt? Try " + self.url,
                          platform="Observatory feed", path="Open the demo",
                          asset="Text only", timing="Test at dusk and count new map opens",
                          source_ids=["S1"])
        self.pass_review = dict(approved=True, reason="The reader can use the named demo.")

    def test_repair_video_link_before_editor_instead_of_at_export(self):
        for platform in ("Instagram Reels","TikTok","YouTube Shorts"):
            bad = dict(self.draft,platform=platform)
            fixed = dict(bad,post="Find the three stars. Tap the profile link.",path=self.url)
            ask = Mock(side_effect=[bad,fixed,self.pass_review])
            out = social.run(self.brief,dict(self.data,platform=platform),ask)
            self.assertFalse(out["challenge"])
            self.assertEqual([c.kwargs["stage"] for c in ask.call_args_list],
                             ["social_draft","social_draft","social_review"])
            self.assertIn("link-free",ask.call_args_list[1].kwargs["payload"]["correction"])
            self.assertNotIn(self.url,out["artifacts"][0]["body"])

    def test_postiz_feed_repaired_before_approval_and_packaged(self):
        from icarus.postiz import package
        data = dict(self.data,platform="X",export="postiz")
        bad = dict(self.draft,platform="X",post="Check our profile.",path=self.url)
        good = dict(self.draft,platform="X")
        ask = Mock(side_effect=[bad,good,self.pass_review])
        row = perform("social",self.brief,data,ask)
        self.assertEqual(ask.call_args_list[0].kwargs["payload"]["inputs"]["limit"],280)
        self.assertEqual(ask.call_args_list[1].kwargs["stage"],"social_draft")
        post = package(dict(operator="social",data=data),row,
                       dict(provider="x",integration_id="sample"),"2026-12-12")
        self.assertEqual(post["type"],"draft")
        self.assertEqual(post["posts"][0]["value"][0]["content"],good["post"])

    def test_feedback_is_job_local_and_separate_review_edits_once(self):
        ask = Mock(side_effect=[self.draft, dict(approved=False, reason="Be specific."),
                                self.draft, self.pass_review])
        result = social.run(self.brief, dict(self.data, feedback="Address a stargazer"), ask)
        self.assertEqual([c.kwargs["stage"] for c in ask.call_args_list],
                         ["social_draft", "social_review"] * 2)
        self.assertNotIn("correction", ask.call_args_list[0].kwargs["payload"])
        self.assertEqual(ask.call_args_list[2].kwargs["payload"]["correction"], "Be specific.")
        self.assertFalse(result["challenge"])
        self.assertEqual(result["artifacts"][0]["body"], self.draft["post"])
        self.assertIn("dusk", result["artifacts"][1]["body"])
        self.assertNotIn("feedback", self.data)
        self.assertNotIn("feedback", self.brief)

    def test_indirect_link_in_path_and_destination_from_mandate(self):
        ask = Mock(side_effect=[dict(self.draft, post="Tap the profile link to try identifying Orion.",
                                     path="Profile link " + self.url), self.pass_review])
        result = social.run(dict(self.brief, goal="Try " + self.url), {}, ask)
        self.assertFalse(result["challenge"])
        self.assertEqual(ask.call_args.kwargs["payload"]["inputs"], {})
        self.assertEqual(ask.call_args.kwargs["payload"]["destination"], self.url)

    def test_failed_second_review_and_unknown_links_withhold_everything(self):
        bad = dict(approved=False, reason="Claim needs evidence.")
        for draft in (self.draft, dict(self.draft, post=self.url + " [extra](https://other.invalid)"),
                      dict(self.draft, platform="Other feed"), dict(self.draft, post="Too long" * 800)):
            with self.subTest(platform=draft["platform"]):
                ask = Mock(side_effect=lambda **k: draft if k["stage"] == "social_draft" else bad)
                result = social.run(self.brief, self.data, ask)
                self.assertTrue(result["challenge"])
                self.assertFalse(result["artifacts"])
                self.assertEqual(ask.call_count, 4 if draft == self.draft else 2)

    def test_markdown_cannot_disguise_a_foreign_url(self):
        for label, target in (("https://other.invalid", self.url), ("other.invalid", self.url),
                              (self.url, "https://other.invalid"), (self.url, "mailto:x@example.org")):
            with self.subTest(label=label, target=target):
                bad = dict(self.draft, post=f"Explore [{label}]({target})")
                ask = Mock(side_effect=[bad, bad])
                result = social.run(self.brief, self.data, ask)
                self.assertTrue(result["challenge"])
                self.assertFalse(result["artifacts"])
                self.assertEqual([c.kwargs["stage"] for c in ask.call_args_list], ["social_draft"] * 2)
        good = dict(self.draft, post=f"Open [the demo]({self.url}) to identify Orion.")
        ask = Mock(side_effect=[good, self.pass_review])
        self.assertFalse(social.run(self.brief, self.data, ask)["challenge"])

    def test_review_requires_clear_mechanics_and_protects_people_in_examples(self):
        bad = dict(self.draft, post="A reader says ‘I saw something’ " + self.url)
        fix = dict(approved=False, reason="Drop the quote and explain the first step.")
        clean = dict(self.draft, post="Open the demo to identify Orion. " + self.url)
        ask = Mock(side_effect=[bad, fix, clean, self.pass_review])
        result = social.run(self.brief, self.data, ask)
        write, review, edit, _ = ask.call_args_list
        self.assertIn("what the reader does first", write.kwargs["instructions"])
        self.assertIn("quoting raw examples", review.kwargs["instructions"])
        self.assertIn("how the product works", review.kwargs["instructions"])
        self.assertEqual(edit.kwargs["payload"]["correction"], fix["reason"])
        self.assertEqual(result["work"], clean["post"])

    def test_registered_worker_cites_its_origins(self):
        ask = Mock(side_effect=[self.draft, self.pass_review])
        result = perform("social", self.brief, self.data, ask)
        self.assertEqual(result["operator"], "social")
        self.assertEqual(result["origins"], list(social.SOURCES))
        self.assertEqual(ask.call_args.kwargs["payload"]["upstream"], result["origins"])

    def test_budget_for_condensing_counts_links(self):
        ask = Mock(side_effect=[self.draft, dict(self.draft, post="Try "+self.url), self.pass_review])
        result = social.run(self.brief, dict(self.data, limit=len(self.url)+4), ask)
        self.assertEqual(ask.call_args_list[1].kwargs["stage"], "social_draft")
        self.assertIn("Condense", ask.call_args_list[1].kwargs["payload"]["correction"])
        self.assertEqual(result["work"], "Try "+self.url)

    def test_missing_destination_and_invalid_inputs(self):
        ask = Mock()
        self.assertTrue(social.run(self.brief, {}, ask)["challenge"])
        for params in [dict(limit=True), dict(platform=3), dict(destination="http://example.invalid"),
                       dict(publish=True), dict(destination="https://[")]:
            with self.assertRaises(Stop):
                social.run(self.brief, params, ask)
        ask.assert_not_called()
        with self.assertRaises(Stop):
            social.run(self.brief, self.data, Mock(return_value=dict(self.draft, source_ids=["S2"])))
