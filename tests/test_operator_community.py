"""Private fixtures only. The model stub never makes a network call."""
from unittest import TestCase
from unittest.mock import Mock

from icarus.evidence import Stop
from icarus.operators import community


def source(id_, claim, date="2026-04-01"):
    return dict(id=id_, url=f"https://example.org/{id_}", claim=claim, published=date)


class CommunityTests(TestCase):
    def setUp(self):
        self.sources = [
            source("S1", "Can I match yarn colours with a camera?"),
            source("S2", "Relevant tools allowed, disclose your role, one link."),
            source("S3", "Can I match yarn colours? Edit, solved."),
        ]
        self.brief = dict(goal="Introduce a yarn colour matcher", as_of="2026-04-02T08:00:00Z",
                          question="Who needs a match?", deliverable="Draft",
                          sources=self.sources, remaining=dict(minutes=10, cash=0))
        self.url = "https://example.invalid/try"
        self.post = dict(source="S1", rules="S2", author="forum:a", links=True)
        self.data = dict(posts=[self.post], exclude=[], destination=self.url)
        self.yes = dict(source="S1", fit=True, allowed=True, evidence="match yarn colours",
                        reason="Unresolved question", reply=f"I built a yarn matcher. Try {self.url}")
        self.no = dict(source="S3", fit=False, allowed=False, evidence="solved",
                       reason="Already solved", reply="")
        self.ask = Mock(return_value=dict(decisions=[self.yes]))

    def run_job(self):
        return community.run(self.brief, self.data, self.ask)

    def test_usable_draft_with_post_rules_and_skipped_reason(self):
        self.data["posts"].append(dict(source="S3", rules="S2", author="forum:b"))
        self.ask.return_value["decisions"].append(self.no)
        out = self.run_job()
        self.assertFalse(out["challenge"])
        self.assertEqual(out["source_ids"], ["S1", "S2", "S3"])
        self.assertEqual(len(out["artifacts"]), 1)
        self.assertEqual(self.yes["reply"], out["artifacts"][0]["body"])
        self.assertIn("S1", out["artifacts"][0]["title"])
        self.assertIn("S2", out["artifacts"][0]["title"])
        self.assertIn("right to post", out["finding"])
        self.assertIn("Already solved", out["finding"])
        self.assertNotIn("forum:a", str(self.ask.call_args))

    def test_transitive_exclusions_even_on_stale_alias(self):
        self.post["aliases"] = ["chat:b"]
        self.sources[2]["published"] = "2025-01-01"
        self.data["posts"].append(dict(source="S3", rules="S2", author="chat:b", aliases=["forum:c"]))
        self.data["exclude"] = ["forum:@C"]
        self.assertEqual(community.suppressed_sources(self.data, self.sources), {"S1", "S3"})
        out = self.run_job()
        self.assertTrue(out["challenge"])
        self.assertIn("S1 opt-out", out["finding"])
        self.assertIn("S3 opt-out", out["finding"])
        self.assertNotIn("forum:", str(out))
        self.ask.assert_not_called()

    def test_only_latest_in_linked_group_and_future_disallowed(self):
        self.sources[0]["published"] = "2026-03-29"
        self.data["posts"].append(dict(source="S3", rules="S2", author="chat:b", aliases=["forum:a"]))
        self.ask.return_value = dict(decisions=[self.no])
        out = self.run_job()
        self.assertEqual(out["artifacts"], [])
        self.assertIn("S1 duplicate alias", out["finding"])
        self.sources[2]["published"] = "2026-04-03"
        self.ask.return_value = dict(decisions=[self.yes])
        self.assertEqual(len(self.run_job()["artifacts"]), 1)

    def test_no_exclusions_or_missing_access_holds_before_model(self):
        self.assertEqual(community.suppressed_sources({}, []), set())
        self.data.pop("exclude")
        self.assertEqual(community.suppressed_sources(self.data, self.sources), {"S1"})
        self.assertTrue(self.run_job()["challenge"])
        self.data = {}
        self.assertTrue(self.run_job()["challenge"])
        self.ask.assert_not_called()

    def test_unverified_matches_and_bad_copy_are_rejected(self):
        for changes in (dict(fit=False), dict(allowed=False), dict(evidence="invented"),
                        dict(source="S2"), dict(reply="I built this. "+self.url+"x"),
                        dict(reply="I built this. "+self.url+" https://example.com"),
                        dict(reply="Ask a founder here "+self.url),
                        dict(reply="Buy here "+self.url), dict(reply="I made [name] "+self.url)):
            self.ask.return_value = dict(decisions=[dict(self.yes, **changes)])
            with self.subTest(changes=changes), self.assertRaises(Stop):
                self.run_job()

    def test_unlinked_requires_no_url(self):
        self.post["links"] = False
        with self.assertRaises(Stop):
            self.run_job()
        self.yes["reply"] = "I built Yarn. Photograph the skein in daylight for a match."
        self.assertTrue(self.run_job()["artifacts"])

    def test_reused_copy_stops(self):
        self.data["posts"].append(dict(source="S3", rules="S2", author="forum:b", links=True))
        self.ask.return_value = dict(decisions=[self.yes, dict(self.yes, source="S3")])
        with self.assertRaises(Stop):
            self.run_job()

    def test_bounded_batches_through_existing_host(self):
        for i in range(4, 9):
            sid = f"S{i}"
            self.sources.append(source(sid, "Solved"))
            self.data["posts"].append(dict(source=sid, rules="S2", author=f"forum:{i}"))
        self.ask.side_effect = [
            dict(decisions=[self.yes]+[dict(self.no, source=f"S{i}") for i in range(4, 8)]),
            dict(decisions=[dict(self.no, source="S8")])]
        self.assertEqual(len(self.run_job()["artifacts"]), 1)
        self.assertEqual([len(c.kwargs["payload"]["posts"]) for c in self.ask.call_args_list], [5, 1])

    def test_mixed_stale_and_eligible_rows(self):
        self.yes["reply"] = "I’m the founder of Yarn. Try this "+self.url
        self.sources[2]["published"] = "2025-12-01"
        self.data["posts"].append(dict(source="S3", rules="S2", author="forum:b"))
        result = self.run_job()
        self.assertIn("S3 stale", result["finding"])
        self.assertEqual(result["artifacts"][0]["body"], self.yes["reply"])

    def test_malformed_post_fails_closed_even_without_ledger(self):
        data = dict(posts=[dict(self.post, aliases=[None])])
        with self.assertRaises(Stop):
            community.suppressed_sources(data, self.sources)

    def test_invalid_inputs(self):
        for value in (dict(max_age_days=-1), dict(exclude=["a"]), dict(posts=[{}]),
                      dict(destination="https://[host"), dict(posts=[self.post, self.post])):
            with self.subTest(value=value), self.assertRaises(Stop):
                community.run(self.brief, dict(self.data, **value), self.ask)
