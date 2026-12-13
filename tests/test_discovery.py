from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from icarus import lead, work
from icarus.evidence import Stop, read
from icarus.session import _load


class Discovery(TestCase):
    def setUp(self):
        self.spec = read(Path(__file__).resolve().parents[1]/"examples"/"discovery.json")
        self.pages = self.spec["jobs"][0]["data"]["pages"]
        self.posts = self.spec["jobs"][1]["data"]["posts"]

    def test_local_replay_and_simple_alternatives(self):
        with TemporaryDirectory() as root, patch("icarus.meter.Provider", side_effect=AssertionError):
            app = work.Work.start(root, self.spec)
            self.assertEqual(app.advance(), [])
            self.assertEqual(app.advance(), [])
            seo, patterns = _load(app.folder/"report.json")["results"]
        self.assertFalse(seo["challenge"] or patterns["challenge"])
        largest = max(self.pages, key=lambda p: p["queries"][0]["impressions"])
        self.assertTrue(largest["noindex"])
        self.assertNotIn(largest["url"], seo["finding"])
        self.assertIn("417 impressions", seo["finding"])
        self.assertNotIn(max(self.posts, key=lambda p:p["views"])["format"], patterns["finding"])
        self.assertIn("play the result first", patterns["finding"])

    def test_lead_has_same_workers_and_supplied_evidence(self):
        inputs = {j["operator"]:j["data"] for j in self.spec["jobs"]}
        seed = dict(gaps="No campaign results.", sources=[
            dict(s, published="unknown", market="unknown") for s in self.spec["sources"]])
        config = lead.options(dict(phase="prelaunch"), dict(cash=0, minutes=10), "ChatGPT",
                              strategy=dict(cash=0, hours=1), autonomous=True,
                              seed=seed, operate=True, inputs=inputs)
        self.assertTrue(inputs.keys() <= config["operators"].keys())

    def test_independent_search_and_actual_handoff_with_exclusions(self):
        self.spec["jobs"].append(dict(operator="social", question="Write the trial post.", after=2,
              data=dict(platform="Orbit", destination="https://loopcount.example/try")))
        self.posts[-1]["opted_out"] = True
        self.pages.append(dict(public=False, url=self.spec["sources"][0]["url"]+"?utm_campaign=hide"))
        blocked = work.run_jobs(work.prepare(self.spec),"today",Mock(side_effect=AssertionError))
        self.assertEqual([r["challenge"] for r in blocked],[False, True, True])
        self.pages.pop()
        draft = dict(post="Tap four beats to set a tempo. https://loopcount.example/try",
                     path="Open the trial", platform="Orbit", source_ids=["S4"],
                     timing="Before practice", asset="First show 92 BPM")
        ask = Mock(side_effect=[draft,dict(approved=True,reason="Ready for human review")])
        rows = work.run_jobs(work.prepare(self.spec),"today",ask)
        self.assertFalse(any(r["challenge"] for r in rows))
        payload = ask.call_args_list[0].kwargs["payload"]
        self.assertIn("play the result first", payload["brief"]["deliverable"])
        self.assertNotIn("celebrity cameo", str(payload))
        self.assertNotIn("echo", str(rows))

    def test_linked_identity_and_distinct_platform(self):
        self.posts[-1].update(account="@PULSE", platform="Other", opted_out=True)
        self.assertIn("pulse", work.prepare(self.spec)["sources"][0]["claim"])
        self.spec["jobs"].append(dict(operator="creators", question="Compare candidates",
             data=dict(candidates=[dict(name="Pulse", source_id="S6", opted_out=True)])))
        spec = work.prepare(self.spec)
        self.assertEqual(spec["sources"][0]["market"], "withheld")
        self.assertEqual(spec["sources"][5]["market"], "withheld")

    def test_conflicting_permissions_across_jobs(self):
        self.spec["jobs"].append(dict(operator="seo", question="Inspect",
            data=dict(pages=[dict(public=False, url=self.pages[1]["url"])])))
        with self.assertRaises(Stop):
            work.prepare(self.spec)

    def test_aliases_and_conflicting_destinations(self):
        source = self.spec["sources"][0]
        self.spec["sources"].append(dict(source, url=source["url"]+"?utm_source=alias"))
        with self.assertRaises(Stop):
            work.prepare(self.spec)
        self.spec["sources"].pop()
        self.posts[0]["opted_out"] = True
        self.pages[1]["url"] = source["url"]
        with self.assertRaises(Stop):
            work.prepare(self.spec)
        self.pages[1]["public"] = False
        self.spec["goal"] += " " + source["url"]
        with self.assertRaises(Stop):
            work.prepare(self.spec)

    def test_ineligible_private_pages_still_mask_shared_claims(self):
        url = "http://example.local/internal"
        self.spec["sources"].append(dict(url=url,claim="Hidden page."))
        self.pages.append(dict(public=False, url=url))
        self.assertNotIn("Hidden page.", str(work.prepare(self.spec)))
        self.posts[0]["account"] = "@ pulse"
        with self.assertRaises(Stop):
            work.prepare(self.spec)
