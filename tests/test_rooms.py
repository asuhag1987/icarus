"""Synthetic public placements, true holds and restart tests. No accounts or network."""
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from icarus import operators, scout, work
from icarus.evidence import Stop, read
from icarus.runner import put
from icarus.session import _load


EX = Path(__file__).resolve().parents[1] / "examples"


class Rooms(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.spec = read(EX/"rooms.json")
        self.tape = read(EX/"rooms-answers.json")
        self.today = self.tape["as_of"]
        self.replies = self.tape["recorded"]

    def ask(self, stage, payload, **_):
        self.assertNotIn("No verified posting terms", str(payload))
        self.assertNotIn("upstream", payload)
        self.assertNotIn("method_documents", payload)
        return self.replies[stage][0]

    def run_all(self):
        return work.run_jobs(work.prepare(self.spec), self.today, self.ask)

    def test_thread_only_permission_supports_a_comment_without_a_title(self):
        self.spec["jobs"] = self.spec["jobs"][:1]
        room = self.spec["jobs"][0]["data"]
        room.pop("flair")
        room["thread"] = "S1"
        rule = "Only disclosed links in this week's maker thread are allowed."
        self.spec["sources"][0].update(url="https://www.reddit.com/r/MadeUp/comments/demo",claim=rule)
        copy = self.replies["community_reddit"][0]
        copy.update(rule_quote=rule,title="")
        self.assertTrue(self.run_all()[0]["challenge"])
        self.spec["sources"][0]["url"] = "https://www.reddit.com/r/GuitarSandbox/comments/demo"
        result, = self.run_all()
        self.assertFalse(result["challenge"])
        self.assertIn("comment on S1",result["artifacts"][0]["title"])
        copy["title"] = "Incorrect standalone title"
        self.assertTrue(self.run_all()[0]["challenge"])

    def test_room_only_permission_with_an_exercise_and_no_link(self):
        self.spec["jobs"] = self.spec["jobs"][:2]
        for i, job in enumerate(self.spec["jobs"]):
            job["data"].pop("destination")
            job["data"]["links"] = False
            rule = "A maker may demonstrate here with disclosure. No links."
            self.spec["sources"][i*2]["claim"] = rule
            draft = self.replies["community_"+job["operator"]][0]
            draft.update(body=draft["body"].split("https:")[0].strip(),rule_quote=rule,
                         check="Observe participation. Product starts are unknown.")
        rows = self.run_all()
        self.assertTrue(all(not r["challenge"] and "https://" not in r["work"] for r in rows))
        self.replies["community_discord"][0]["body"] += " Visit https://tool.example/try"
        self.assertTrue(self.run_all()[1]["challenge"])

    def test_removed_post_and_pending_channel_stop_before_writing(self):
        self.spec["jobs"] = self.spec["jobs"][:2]
        for job, state in zip(self.spec["jobs"], ("removed","pending")):
            job["data"]["prior_status"] = state
        r, d = work.run_jobs(work.prepare(self.spec),self.today,Mock(side_effect=AssertionError))
        self.assertIn("Do not repost",r["work"])
        self.assertIn("queue",d["work"])
        self.assertTrue(r["challenge"] and d["challenge"])

    def test_rules_cannot_come_from_another_subreddit(self):
        self.spec["jobs"] = self.spec["jobs"][:1]
        self.spec["sources"][0]["url"] = "https://www.reddit.com/r/GuitarSandboxExtra/about/rules"
        row, = work.run_jobs(work.prepare(self.spec),self.today,Mock(side_effect=AssertionError))
        self.assertTrue(row["challenge"])

    def test_native_drafts_and_holds(self):
        rows = self.run_all()
        self.assertEqual(len(operators.TEAM), 16)
        self.assertEqual([r["challenge"] for r in rows], [False, False, True, True])
        self.assertEqual(rows[0]["source_ids"], ["S1","S2"])
        self.assertEqual(rows[1]["source_ids"], ["S3","S4"])
        self.assertIn("My Tool", rows[0]["artifacts"][0]["title"])
        self.assertIn("#showcase", rows[1]["artifacts"][0]["title"])
        self.assertNotIn("r/GuitarSandbox", str(rows[1]))
        self.assertNotIn("Private placement", rows[1]["work"])
        self.assertNotIn("Sunday", rows[0]["work"])
        self.assertFalse(rows[2]["artifacts"])
        page = work.rooms_demo(self.root).read_text()
        self.assertIn("#showcase",page)
        self.assertIn("Nothing posted",page)

    def test_same_operator_can_receive_a_delegated_assignment(self):
        spec = work.prepare(self.spec)
        j = spec["jobs"][1]
        brief = dict(question=j["question"], deliverable=j["deliverable"], sources=spec["sources"],
                     goal=spec["goal"], as_of=self.today)
        result = operators.perform("community",brief,j["data"],self.ask)
        self.assertEqual(result["artifacts"],self.run_all()[1]["artifacts"])

    def test_a_placement_cannot_bypass_reply_exclusions(self):
        j = self.spec["jobs"][0]
        j["data"].update(posts=[dict(source="S2",rules="S1",author="forum:x")],exclude=["forum:x"])
        self.spec["jobs"].append(dict(operator="listening",question="Check audience"))
        with self.assertRaises(Stop):
            work.prepare(self.spec)

    def test_unknown_terms_access_dates_and_exclusions(self):
        self.spec["jobs"] = self.spec["jobs"][:1]
        job = self.spec["jobs"][0]
        initial = deepcopy(job["data"])
        for change in (dict(eligible=None),dict(links=False),dict(promotion="yes"),
                       dict(checked_on="2026-12-12"),dict(signal="S1"),dict(venue="")):
            with self.subTest(change=change):
                job["data"] = dict(initial, **change)
                out, = work.run_jobs(work.prepare(self.spec),self.today,
                                     Mock(side_effect=AssertionError("Unexpected request")))
                self.assertTrue(out["challenge"])
        job["data"] = initial
        self.spec["sources"][0]["published"] = "2026-12-14"
        self.assertTrue(self.run_all()[0]["challenge"])
        self.spec["sources"][0]["published"] = "2026-12-11"
        self.spec["jobs"].append(dict(operator="community", question="Screen requests",
            data=dict(posts=[dict(source="S2",rules="S1",author="forum:x")], exclude=["forum:x"])))
        self.assertTrue(self.run_all()[0]["challenge"])

    def test_invented_rules_links_pings_and_private_rejection(self):
        for stage, change in [
            ("community_reddit",dict(rule_quote="All ads are welcome.")),
            ("community_reddit",dict(title="")),
            ("community_discord",dict(title="Headline")),
            ("community_discord",dict(body="We built LoopEar @everyone https://loop.example/try")),
            ("community_discord",dict(body="We built LoopEar https://loop.example/try/fake")),
            ("community_reddit",dict(body="We built LoopEar bad.example https://loop.example/try")),
            ("community_discord",dict(body="Try it https://loop.example/try")),
            ("community_reddit_review",dict(approved=False,reason="Wrong venue."))]:
            with self.subTest(change=change):
                old = self.replies[stage][0]
                self.replies[stage] = [dict(old,**change)]
                out = self.run_all()[int("discord" in stage)]
                self.assertTrue(out["challenge"])
                self.assertFalse(out["artifacts"])
                self.replies[stage] = [old]

    def test_restart_and_replay(self):
        with patch.object(work, "timestamp", return_value=self.today):
            app = work.Work.start(self.root, self.spec)
        files = app.advance()
        for _ in range(2):
            self.assertEqual(len(files),2)
            replies = []
            for file in files:
                task = read(file)
                path = self.root/file.name
                put(path,dict(binding=task["binding"],output=self.ask(**task)))
                replies.append(path)
            files = work.Work(self.root, app.run).advance(replies)
        self.assertEqual(files,[])
        self.assertEqual(work.Work(self.root, app.run).advance(),[])
        result = _load(app.folder/"report.json")
        self.assertEqual([r["challenge"] for r in result["results"]],[False,False,True,True])

    def test_disallowed_reply_rules_do_not_go_to_writer_early(self):
        spec = read(EX/"brief.json")
        spec["jobs"] = spec["jobs"][:1]
        for post in spec["jobs"][0]["data"]["posts"]:
            ix = int(post["rules"][1:])-1
            spec["sources"][ix]["published"] = "2027-01-01"
        out, = work.run_jobs(work.prepare(spec), self.today, Mock(side_effect=AssertionError("Future rules")))
        self.assertTrue(out["challenge"])

    def test_newer_post_cannot_erase_an_eligible_alias_with_future_rules(self):
        from icarus.operators import community
        sources = {"S1": dict(published="2026-12-10",claim="old"),
                   "S2": dict(published="2026-12-11",claim="new"),
                   "S3": dict(published="2026-12-10",claim="current"),
                   "S4": dict(published="2027-01-10",claim="future")}
        posts = [dict(source="S1",rules="S3",author="forum:a"),
                 dict(source="S2",rules="S4",author="forum:b",aliases=["forum:a"])]
        rows, _ = community._candidates(posts,sources,set(),30,community.fog.parse_day(self.today))
        self.assertEqual(list(rows),["S1"])

    def test_scout_never_infers_access(self):
        result = dict(sources=self.spec["sources"][:2],gaps="Account eligibility unverified.")
        for item in result["sources"]:
            item["market"] = "fiction"
        client = Mock()
        client.request.return_value = result
        with patch.object(scout,"Provider",return_value=client) as api, redirect_stdout(StringIO()):
            scout.main(["reddit","--public-topic","music practice"], self.root)
            api.assert_not_called()
            scout.main(["reddit","--public-topic","music practice","--model","sim","--allow-calls","1"],self.root)
        call = client.request.call_args.kwargs
        self.assertEqual(call["searches"],5)
        self.assertEqual(set(call["payload"]),{"as_of","assignment"})
        self.assertNotIn("LoopEar",str(call))
        worksheet, = self.root.glob("private/scouts/*/placement.json")
        row = read(worksheet)["jobs"][0]["data"]
        self.assertIsNone(row["eligible"])
        self.assertIsNone(row["promotion"])
        with self.assertRaises(Stop):
            scout.request("discord","@member https://private.example",self.today)
