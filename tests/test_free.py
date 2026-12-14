from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import json

from icarus import operators, work
from icarus.evidence import Stop, digest, read
from icarus.free import GROUPS, build, collect, visibility
from icarus.free.__main__ import main
from icarus.free.common import match_phrases, search
from icarus.session import Pending


class FreeTests(TestCase):
    def test_all_specialists_reach_decision_or_host_request_offline(self):
        jobs, rooms, counts = set(), set(), {}
        def pending(**req):
            self.assertTrue(req["stage"])
            raise Pending()
        with TemporaryDirectory() as root, patch("socket.socket", side_effect=AssertionError):
            for group in GROUPS:
                folder, roles = build(group, root=Path(root))
                self.assertEqual(folder.stat().st_mode & 0o777, 0o700)
                for path in folder.iterdir():
                    self.assertEqual(path.stat().st_mode & 0o777, 0o600)
                original, report = read(folder/"input.json"), read(folder/"report.json")
                self.assertEqual(report["sha256"], digest(original))
                spec = work.prepare(read(folder/"brief.json"))
                self.assertEqual(roles, [j["operator"] for j in spec["jobs"]])
                jobs.update(roles)
                results = work.run_jobs(spec,"2026-12-14T12:00:00Z",pending)
                for job, result in zip(spec["jobs"], results):
                    if job["operator"] == "community":
                        rooms.add(job["data"]["platform"])
                    if result is not None:
                        self.assertFalse(result["challenge"], result["work"])
                        self.assertTrue(result["artifacts"])
                        counts[job["operator"]] = result["finding"]
        self.assertEqual(jobs, set(operators.TEAM))
        self.assertEqual(rooms, {"reddit","discord"})
        self.assertEqual(set(counts), {"patterns","seo","store_check","ad_research","paid"})

    def test_no_job_or_automatic_retry_on_missing_evidence(self):
        data = visibility.demo()
        data["captures"][0]["results"] = [dict(engine="Unavailable",status="empty")]
        with TemporaryDirectory() as root:
            path, roles = build("visibility",data,root=Path(root))
            self.assertEqual(roles,[])
            self.assertEqual([f.name for f in path.iterdir()], ["report.json"])
        with redirect_stdout(StringIO()), patch("socket.socket",side_effect=AssertionError):
            for args in ([], ["ads"], ["ads","--demo","--capture","raw"], ["search","missing-file"]):
                with self.assertRaises(SystemExit):
                    main(args)

    def test_query_is_literal_and_ties_are_stable(self):
        docs = ["map", "map OR bridge", "bridge", "map OR bridge"]
        self.assertEqual(search(docs,'map" OR "bridge'),[1,3])
        self.assertEqual(match_phrases(docs, ["map bridge"]), {})
        self.assertEqual(search(["Café noir"], "cafe"), [0])
        with self.assertRaises(Stop):
            search(docs, "*")

    @patch("icarus.free.collect.HTTPConnection")
    def test_single_query_never_reads_a_mission_and_never_follows_links(self, connect):
        with self.assertRaises(Stop):
            collect.capture("searxng", "a@b.example", 8080)
        connect.assert_not_called()
        conn = connect.return_value
        res = conn.getresponse.return_value
        res.status = 302
        with self.assertRaises(Stop):
            collect.capture("searxng", "paint tiles", 8080)
        conn.request.assert_called_once_with("GET", "/search?q=paint+tiles&format=json")
        connect.assert_called_once_with("127.0.0.1", 8080, timeout=60)
        res.read.assert_not_called()
        conn.close.assert_called_once()
        res.status = 200
        res.read.return_value = json.dumps(dict(query="paint tiles", suggestions=["tile ideas"],
                                         results=[dict(url="https://tools.example/")])).encode()
        search = collect.capture("searxng","paint tiles",8080)
        with self.assertRaises(Stop):
            collect.capture("searxng","wrong question",8080)
        res.read.return_value = json.dumps(dict(choices=[
            dict(finish_reason="length",message=dict(content="Use the free tool."))])).encode()
        local = collect.capture("llama","paint tiles",8081)
        with TemporaryDirectory() as root:
            p, roles = build("search",dict(goal="Draft a page.",domain="tile.example"),
                             captures=[search],root=Path(root))
            self.assertEqual(roles, ["search_copy"])
            self.assertNotIn("content",read(p/"brief.json"))
            sample = dict(goal="Check accuracy.",domain="tile.example",brand="Tiles")
            p, roles = build("visibility",sample,captures=[local],root=Path(root))
            self.assertEqual(roles, ["ai_search"])
            self.assertFalse((p/"input.json").exists())
            report = read(p/"report.json")["report"]
            self.assertEqual(report["mention"]["unknown"],1)
            self.assertEqual(report["cited"]["unknown"],1)
