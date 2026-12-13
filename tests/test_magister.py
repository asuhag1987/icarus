"""Fictional response subsets. All HTTP interactions use a local double."""
from contextlib import redirect_stdout
from io import StringIO
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from icarus import magister, work
from icarus.evidence import Stop, digest, encode, read

TASK = dict(goal="Test a fictional garden planner.", question="What should we check next?")
JOB = "10000000-1111-4222-8333-444444444444"
TERM = dict(keyword="garden planner", source="suggestion", opportunity=61,
            intent="commercial", demand="1k-10k", difficulty="easy", position=None,
            action="OMIT")
RIVAL = dict(domain="seeds.example", overlap=35, standing="about_even", search_reach="1k-10k")
AI = dict(job_id=JOB, status="succeeded", kind="ai_visibility_check", credits_charged=0,
          share_url="https://hidden.example/OMIT", report_url="OMIT",
          result=dict(domain="soil.example", mention_rate=50, citation_rate=0,
                      answers=4, failed_answers=1, results=[dict(answer="OMIT", prompt="OMIT")]))


def search(**kwargs):
    return dict(data=dict(domain="soil.example", **kwargs), request_id="OMIT", credits_charged=0)


class MagisterTest(unittest.TestCase):
    @patch("icarus.magister.HTTPSConnection")
    def test_saved_file_to_private_host_request(self, connection):
        rows = [TERM]*10 + [dict(TERM, keyword="OMIT")]
        saved = search(keywords=rows, partial=True, failed_sections=["OMIT"], seed="OMIT")
        with TemporaryDirectory() as temp, redirect_stdout(StringIO()) as output:
            root = Path(temp)
            task, source = root/"task.json", root/"saved.json"
            task.write_text(encode(TASK))
            source.write_text(encode(saved))
            magister.main([str(task), str(source)], root=root)
            path = Path(output.getvalue().strip())
            self.assertEqual(path.parent.resolve(), (root/"private").resolve())
            self.assertEqual(path.stat().st_mode & 0o077, 0)
            spec = read(path)
            self.assertNotIn("OMIT", encode(spec))
            self.assertNotIn("id", spec["sources"][0])
            app = work.Work.start(root, spec)
            packet = read(app.advance()[0])
            self.assertEqual(packet["stage"], "search_copy_specialist")
            payload = packet["payload"]
            self.assertIn("Partial", payload["gaps"])
            self.assertIn("10 of 11", payload["gaps"])
            evidence, = payload["sources"]
            self.assertEqual(evidence["id"], "S1")
            self.assertIn(digest(saved), evidence["claim"])
            self.assertIn("1k-10k", evidence["claim"])
            answer = root/"answer.json"
            answer.write_text(encode(dict(binding=packet["binding"], output=dict(
                finding="The estimate is unverified.", challenge=True, source_ids=["S1"],
                work="Check actual query impressions for this page."))))
            self.assertEqual(app.advance([answer]), [])
            self.assertTrue((app.folder/"Work.html").is_file())
        connection.assert_not_called()

    def test_competitors_and_ai_keep_limits(self):
        for saved, role, field, gap in (
            (search(competitors=[RIVAL], note="OMIT"), "search_copy", "seeds.example", "overlap"),
            (AI, "ai_search", '"citation_rate": 0', "failed")
        ):
            spec = work.prepare(magister.brief(TASK, saved))
            job, = spec["jobs"]
            self.assertEqual(job["operator"], role)
            self.assertIn(gap, job["data"]["gaps"])
            self.assertIn(field, spec["sources"][0]["claim"])
            self.assertNotIn("OMIT", encode(spec))

    def test_rejects_ambiguous_or_unsafe_inputs(self):
        for saved in (dict(AI, status="running"), dict(AI, status="failed"),
                      dict(AI, kind="site_audit"), dict(AI, result=None), dict(error="OMIT"),
                      dict(AI, result=dict(AI["result"], answers=True)),
                      search(competitors=[RIVAL], keywords=[TERM]), search(competitors=[]),
                      search(competitors=[dict(RIVAL, domain="seeds.example/path")]),
                      search(keywords=[dict(TERM, keyword="mm_live_redacted")],
                             partial=False, failed_sections=[])):
            with self.assertRaises(Stop):
                magister.brief(TASK, saved)

    @patch.dict(os.environ, {"MAGISTER_API_KEY": "dummy-value-for-mock"})
    @patch("icarus.magister.HTTPSConnection")
    def test_single_read_and_refusals(self, connection):
        with self.assertRaises(Stop):
            magister._get_job(JOB+"/report")
        connection.assert_not_called()
        client = connection.return_value
        reply = client.getresponse.return_value
        reply.status = 302
        with self.assertRaises(Stop):
            magister._get_job(JOB)
        reply.read.assert_not_called()
        client.request.assert_called_once_with("GET", "/v1/jobs/"+JOB,
            headers={"Authorization": "Bearer dummy-value-for-mock"})
        connection.assert_called_once_with("api.magistermarketing.com", timeout=15)
        client.close.assert_called_once()
        reply.status = 200
        reply.read.return_value = encode(dict(AI, job_id="different")).encode()
        with self.assertRaises(Stop):
            magister._get_job(JOB)
        reply.read.return_value = encode(AI).encode()
        spec = magister.brief(TASK, magister._get_job(JOB))
        self.assertNotIn("dummy-value-for-mock", encode(spec))
        self.assertNotIn(JOB, encode(spec))
