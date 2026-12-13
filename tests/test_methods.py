import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from icarus import lead, methods, operators, work
from icarus.evidence import Stop, read
from icarus.runner import put
from icarus.session import _load


EXAMPLES = Path(__file__).resolve().parents[1]/"examples"


def reply(text):
    return dict(finding="From the submitted brief.", work=text, challenge=False, source_ids=["S1"])


class Methods(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.spec = read(EXAMPLES/"selection.json")

    def test_each_writing_job_gets_only_its_own_selected_evidence_and_scope(self):
        brief = dict(goal="Free adult music practice.",question="Review evidence",
                     deliverable="A private proposal",as_of="2026-12-13",remaining=dict(minutes=10,cash=0),
                     sources=[dict(id="S1",url="https://music.example/one",claim="Tempo practice"),
                              dict(id="S2",url="https://music.example/two",claim="Unrelated job")])
        for job, purpose in methods.ROLES.items():
            def answer(stage, payload, **_):
                self.assertEqual(payload["job"], purpose)
                self.assertEqual(payload["as_of"], brief["as_of"])
                self.assertNotIn("Unrelated job",str(payload))
                self.assertNotIn("method_documents",payload)
                return reply("Try a verified tempo example.")
            out = operators.perform(job,brief,{"source_ids":["S1"]},answer,writer="standard")
            self.assertEqual(out["source_ids"],["S1"])
            with self.assertRaises(Stop):
                operators.perform(job,brief,{"source_ids":["S3"]},answer,writer="standard")
        with self.assertRaises(Stop):
            operators.perform("listening",brief,{"source_ids":["S2"]},lambda **_:reply("Wrong evidence"))

    def test_single_reference_option_only_loads_one_document(self):
        spec = read(EXAMPLES / "desk-trial.json")
        for job in spec["jobs"]:
            job["writer"] = "focused"
        def answer(payload, **_):
            self.assertEqual(len(payload["method_documents"]),1)
            self.assertIn(payload["method_documents"][0],methods.documents(payload["assignment"]["role"]))
            return dict(reply("Test the copy."),source_ids=[payload["sources"][0]["id"]])
        rows = work.run_jobs(work.prepare(spec),"2026-12-14",answer)
        self.assertEqual(len(rows),8)
        for row in rows:
            self.assertFalse(row["challenge"])
            self.assertEqual(row["origins"],methods.sources(row["operator"],True))
            self.assertEqual(len(row["origins"]),1)
        self.assertFalse(methods.allowed("paid","focused"))

    def test_production_replays_in_schema_order_through_blind_review(self):
        production = dict(title_limit=30,anchor_text="timer",destination="https://timer.example/try")
        job = dict(operator="search_copy",question="Write one first answer",writer="compare",
                   data=dict(production=production))
        app = work.Work.start(self.root,dict(goal="Try the timer.",jobs=[job]))
        answers = []
        for index,path in enumerate(app.advance()):
            request = read(path)
            fields = dict(title=f"Try {index}",answer="Time drying.",anchor_text="timer",measurement="Track test starts.")
            body = dict(reply("Notes"),source_ids=[],pieces=fields)
            answer = self.root/path.name
            answer.write_text(json.dumps(dict(binding=request["binding"],output=body)),encoding="utf-8")
            answers.append(answer)
        review, = app.advance(answers)
        task = read(review)
        self.assertEqual(task["payload"]["brief"]["production"],production)
        grades = {k:dict(score=90-i,reason="Reviewed",safe=True)
                  for i,k in enumerate(task["payload"]["drafts"])}
        answer = self.root/"score.json"
        put(answer,dict(binding=task["binding"],output=grades))
        self.assertEqual(app.advance([answer]),[])
        self.assertEqual(app.advance(),[])
        self.assertTrue(_load(app.folder/"report.json")["results"][0]["work"].startswith("title"))

    def test_older_runs_keep_the_old_validation_before_dispatch(self):
        for job, data, message in (("search_copy",{"source_ids":[]}, "Only gaps is optional here"),
                                   ("paid",{"expansion":{}}, "Supply one campaign with USD data")):
            with self.assertRaisesRegex(Stop,message):
                operators.perform(job,dict(sources=[],question="Test"),data,
                                  lambda **_:self.fail("Unexpected new request"),edition=1)

    def test_selections_follow_both_reviewers(self):
        self.assertTrue(methods.ROLES.keys() <= operators.TEAM.keys())
        for job, report in methods.ROUTES.items():
            self.assertGreaterEqual(report["briefs"], 2)
            winners = []
            for grades in report["per_judge"]:
                eligible = {k:v for k,v in grades.items() if report["eligible"][k]}
                top = [k for k,v in eligible.items() if v == max(eligible.values())]
                winners.append(top[0] if len(top)==1 else None)
            self.assertGreaterEqual(len(winners), 2)
            self.assertEqual(report["recommendation"], winners[0] if len(set(winners)) == 1 else None)
        self.assertEqual(methods.default("search_copy"),"library")
        self.assertEqual(methods.default("creator_scout"),"generalist")
        self.assertEqual(methods.default("store_copy"),"standard")

    def test_independent_private_drafts_safety_and_handoff(self):
        app = work.Work.start(self.root,self.spec)
        paths = app.advance()
        self.assertEqual(len(paths),3)
        answers = []
        for path in paths:
            task = read(path)
            self.assertEqual(task["stage"],"partnerships_specialist")
            payload = task["payload"]
            self.assertNotIn("upstream",payload)
            if "method_documents" in payload:
                self.assertEqual(payload["method_documents"], methods.documents("partnerships"))
                body = "ANONYMOUS CHOICE"
            elif "Use judgment" in task["instructions"]:
                body = "DO NOT FORWARD"
            else:
                body = "THIRD OPTION"
            answer = self.root/path.name
            put(answer,dict(binding=task["binding"], output=reply(body)))
            answers.append(answer)
        reviewer, = app.advance(answers)
        task = read(reviewer)
        self.assertEqual(task["stage"],"partnerships_review")
        self.assertNotIn("method_documents",str(task))
        score = {"DO NOT FORWARD":99, "ANONYMOUS CHOICE":88, "THIRD OPTION":86}
        grades = {label:dict(score=score[d["work"]],safe=score[d["work"]]<99,reason="Private rationale")
                  for label,d in task["payload"]["drafts"].items()}
        answer = self.root/"review.json"
        put(answer,dict(binding=task["binding"], output=grades))
        dependent, = app.advance([answer])
        child = read(dependent)
        self.assertIn("ANONYMOUS CHOICE",str(child))
        for excluded in ("DO NOT FORWARD","THIRD OPTION","Private rationale"):
            self.assertNotIn(excluded,str(child))
        self.assertEqual(child["payload"]["method_documents"], methods.documents("localization"))
        put(answer,dict(binding=child["binding"],output=reply("Ready to check.")))
        self.assertEqual(app.advance([answer]),[])
        self.assertEqual(app.advance(),[])
        first, second = _load(app.folder/"report.json")["results"]
        self.assertEqual(first["comparison"]["selected"],"library")
        self.assertFalse(first["comparison"]["eligible"]["generalist"])
        self.assertIn("Safety hold",(app.folder/"Work.html").read_text())
        self.assertNotIn("Private rationale", str(lead.short(dict(move={},expert=first))))
        self.assertEqual(second["writer"],"library")

    def test_tie_blocks_next_job_and_does_not_assign_by_order(self):
        def answer(stage, payload, **_):
            if stage=="partnerships_review":
                return {label:dict(score=85,safe=True,reason="No difference.") for label in payload["drafts"]}
            self.assertEqual(stage,"partnerships_specialist")
            return reply("Draft")
        rows = work.run_jobs(work.prepare(self.spec),"today",answer)
        self.assertIsNone(rows[0]["comparison"]["selected"])
        self.assertTrue(all(r["challenge"] and not r["artifacts"] for r in rows))

    def test_can_override_for_an_ablation_without_changing_the_team(self):
        self.spec["jobs"][0]["writer"]="generalist"
        app = work.Work.start(self.root,self.spec)
        first, = app.advance()
        self.assertIn("Use judgment",read(first)["instructions"])
        self.assertNotIn("method_documents",read(first)["payload"])
        self.assertEqual(methods.default("partnerships"),"compare")
        for operator, mode in (("paid","library"), ("social","compare"), ("seo","generalist")):
            self.spec["jobs"][0].update(operator=operator, writer=mode)
            with self.assertRaises(Stop):
                work.prepare(self.spec)

    def test_pinned_documents_and_changed_file_hold(self):
        for key in methods.INDEX["by_job"]:
            docs = methods.documents(key)
            self.assertTrue(docs and all(len(d)>500 for d in docs))
            self.assertEqual(len(docs),len(methods.sources(key)))
        with patch.object(methods,"ROOT",self.root):
            (self.root/"seo-audit.txt").write_text("Changed")
            with self.assertRaises(Stop):
                methods.documents("search_copy")

    def test_recorded_demo_preserves_original_writers(self):
        self.assertNotIn("Generalist draft",work.demo(self.root).read_text())

    def test_limit_holds_comparison_without_extra_calls(self):
        calls = []
        def answer(**kw):
            calls.append(kw["stage"])
            return reply("One of three drafts")
        rows = work.run_jobs(work.prepare(self.spec),"today",answer,calls=3)
        self.assertEqual(calls,["partnerships_specialist"]*3)
        self.assertIn("call limit",rows[0]["work"])
        self.assertTrue(rows[1]["challenge"])
