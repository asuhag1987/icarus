"""Exercise direct assignments, delegation inputs and offline replay without accounts."""
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import crew
from icarus import lead, work
from icarus.evidence import Stop, encode, read
from icarus.runner import put
from icarus.session import _load


EXAMPLES = Path(__file__).resolve().parents[1]/"examples"


class Assignments(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.spec = read(EXAMPLES/"brief.json")
        tape = read(EXAMPLES/"answers.json")
        self.today, self.tape = tape["as_of"], tape["recorded"]

    def ask(self, stage, payload, **_):
        self.assertNotEqual(stage, "research")
        self.assertNotIn(self.spec["sources"][3]["claim"], str(payload))
        self.assertNotIn("other:excluded", str(payload))
        return self.tape[stage].pop(0)

    def test_recorded_demo_is_offline_and_does_not_change_the_team(self):
        with patch("icarus.meter.Provider", side_effect=AssertionError), redirect_stdout(StringIO()):
            crew.main(["work","--demo"], root=self.root)
            crew.main(["workers"], root=self.root)
            with self.assertRaises(Stop):
                crew.main(["work","--demo","--model","no"], root=self.root)
        self.assertFalse((self.root/"private").exists())
        page = (self.root/"runs/work-demo/Work.html").read_text()
        self.assertNotIn(self.spec["sources"][3]["claim"], page)
        self.assertIn("recorded responses", page)
        self.assertIn("Sponsored.", page)
        self.assertIn("25 min", page)

    def test_funding_time_and_dependencies_rejected_before_assignment(self):
        for field, value in [("cash",180.01),("cash",0.001),("minutes",91),("minutes",True),
                             ("operator","unregistered"),("after",1)]:
            bad = deepcopy(self.spec)
            bad["jobs"][0][field] = value
            with self.subTest(field=field), self.assertRaises(Stop):
                work.Work.start(self.root,bad)
        self.assertFalse((self.root/"private").exists())
        self.assertNotIn("id", self.spec["sources"][0])

    def test_parallel_host_then_handoff_replay_and_stale_response(self):
        with patch("icarus.work.timestamp",return_value=self.today):
            app = work.Work.start(self.root,self.spec)
        pending = app.advance()
        self.assertEqual(len(pending), 3)
        seen, old = [], None
        while pending:
            files = []
            for request in pending:
                task = read(request)
                stage = task["stage"]
                if stage=="social_draft":
                    supplied = task["payload"]["brief"]["deliverable"]
                    self.assertIn(encode(reply), supplied)
                out = self.ask(**task)
                if stage=="community_drafts":
                    reply = next(d["reply"] for d in out["decisions"] if d["reply"])
                dest = self.root/stage
                put(dest,dict(binding=task["binding"],output=out))
                seen.append(stage)
                files.append(dest)
            if old:
                with self.assertRaises(Stop):
                    app.advance([old])
            old = files[0]
            pending = app.advance(files)
        self.assertEqual(set(seen[:3]), {"community_drafts","creator_review","paid_campaign"})
        self.assertEqual(seen[-1], "social_review")
        record = _load(app.folder/"report.json")
        self.assertFalse(any(r["challenge"] for r in record["results"]))
        self.assertEqual(len(record["results"]),4)
        self.assertNotIn(self.spec["sources"][3]["claim"],str(record))
        self.assertFalse((self.root/"private/teams").exists())
        self.assertEqual(work.Work(self.root,app.run).advance(),[])

    def test_reject_unsupported_quote_block_dependent_only(self):
        self.tape["community_drafts"][0]["decisions"][0]["evidence"] = "fabricated"
        rows = work.run_jobs(work.prepare(self.spec),self.today,self.ask)
        self.assertEqual([r["challenge"] for r in rows],[True,False,False,True])
        self.assertEqual(rows[0]["artifacts"],[])
        self.assertIn("previous job",rows[3]["work"])
        self.assertTrue(self.tape["social_draft"])

    def test_reject_paid_citation_to_excluded_person(self):
        self.tape["paid_campaign"][0]["source_ids"] = ["S4"]
        rows = work.run_jobs(work.prepare(self.spec),self.today,self.ask)
        self.assertTrue(rows[2]["challenge"])
        self.assertIn("campaign evidence",rows[2]["work"])

    def test_approval_for_api_never_requests_web_or_repeats(self):
        with patch("icarus.work.timestamp",return_value=self.today):
            app=work.Work.start(self.root,self.spec,"mock",2)
        def model(searches, **task):
            self.assertEqual(searches,0)
            return self.ask(**task)
        with patch("icarus.meter.Provider") as provider:
            provider.return_value.request.side_effect=model
            app.advance()
            app.advance()
            self.assertEqual(provider.return_value.request.call_count,2)
        jobs = _load(app.folder/"report.json")["results"]
        self.assertEqual([r["challenge"] for r in jobs],[False,False,True,True])
        self.assertIn("call limit",jobs[2]["work"])

    def test_protected_rows_removed_before_planning_with_bound_evidence(self):
        data={j["operator"]:j["data"] for j in self.spec["jobs"]}
        data["creators"]["candidates"][0]["opted_out"]=True
        seed=dict(sources=self.spec["sources"],gaps="Fictional sources only")
        config=lead.options(dict(phase="prelaunch"),dict(cash=180,minutes=90),"ChatGPT",
                            strategy=dict(cash=180,hours=2),autonomous=True,
                            operate=True,seed=seed,inputs=data)
        for row in seed["sources"][3:5]:
            self.assertNotIn(row["claim"],str(config["seed"]))
        self.assertEqual(config["seed"]["sources"][6],seed["sources"][6])
        with self.assertRaises(Stop):
            lead.findings(seed)
        with self.assertRaises(Stop):
            lead.options(dict(phase="prelaunch"),dict(cash=180,minutes=90),"ChatGPT",inputs=data)

    def test_an_alternate_fragment_cannot_restore_a_blocked_page(self):
        self.spec["sources"][0]["url"]=self.spec["sources"][3]["url"]+"#reply"
        with self.assertRaises(Stop):
            work.prepare(self.spec)

    def test_second_community_batch_shares_exclusions(self):
        copy=deepcopy(self.spec["jobs"][0])
        copy["minutes"]=0
        copy["data"]["exclude"]=["forum:pair"]
        self.spec["jobs"].append(copy)
        ready=work.prepare(self.spec)
        self.assertNotIn(self.spec["sources"][0]["claim"],str(ready))
        self.assertNotIn(self.spec["sources"][3]["claim"],str(ready))

    def test_generalist_can_write_with_existing_checks_and_editor(self):
        for job in self.spec["jobs"]:
            job["writer"]="generalist"
        self.tape["paid_campaign"][0]["daily_cents"]=999999
        seen=[]
        def ask(stage, instructions, payload, **rest):
            seen.append(stage)
            if stage=="social_review":
                self.assertIn("Reject ambiguity",instructions)
            else:
                self.assertIn("Use judgment",instructions)
                self.assertNotIn("upstream",payload)
            return self.ask(stage, payload, **rest)
        rows = work.run_jobs(work.prepare(self.spec),self.today,ask)
        self.assertEqual(seen[-1],"social_review")
        self.assertEqual([r["challenge"] for r in rows],[False,False,True,False])
        self.assertIn("limits",rows[2]["work"])
        self.assertEqual(rows[0]["writer"],"generalist")

    def test_direct_specialist_hides_exclusions_and_respects_source_checks(self):
        extra=dict(operator="specialist",data=dict(role="Search intent"),question="Which page?")
        self.spec["jobs"].append(extra)
        for mode in ["generalist","standard"]:
            spec=work.prepare(self.spec)
            spec["jobs"]=[dict(spec["jobs"][-1],writer=mode)]
            def ask(stage, payload, **_):
                self.assertEqual(stage,"specialist")
                self.assertEqual(payload["assignment"]["role"],"Search intent")
                self.assertNotIn(self.spec["sources"][3]["claim"],str(payload))
                return dict(work="Edit the page",finding="A mismatch",
                            source_ids=[sid],challenge=False)
            for sid in ["S1","S4"]:
                out=work.run_jobs(spec,self.today,ask)[0]
                self.assertEqual(out["challenge"],sid=="S4")
                self.assertEqual(bool(out["artifacts"]),sid=="S1")
        self.spec["jobs"][0]["writer"]="remote"
        with self.assertRaises(Stop):
            work.prepare(self.spec)
