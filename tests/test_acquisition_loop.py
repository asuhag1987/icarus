"""The team has to put a real invitation in front of a new person in rehearsal."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from contextlib import redirect_stdout
from io import StringIO

import check
from icarus import practice, simulation
from icarus.acquisition import verified
from icarus.evidence import Stop, encode
from icarus.runner import put
from icarus.session import Session, _seal
if __package__:
    from .test_practice import evidence, decision
else:
    from test_practice import evidence, decision


class AcquisitionLoop(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        (self.root/"AGENTS.md").write_text("Test acquisition")
        (self.root/"private").mkdir()
        self.path=self.root/"private"/"mission.json"
        self.profile=dict(simulation.profile(),phase="prelaunch")
        put(self.path,self.profile)
        self.team=self.new()
        net=patch("socket.socket.connect",side_effect=AssertionError("Offline only"))
        net.start()
        self.addCleanup(net.stop)

    def new(self):
        return Session.new(self.root,self.profile,1,dict(cash=100,minutes=60),"API",mission=self.path)

    def test_archived_team_cannot_qualify_or_prevent_a_fresh_build(self):
        config=self.team.current()
        config["setup"]["adaptive"]=dict(strategy={},operate=True)
        _seal(self.team.config,config)
        with redirect_stdout(StringIO()) as msg:
            check.acquisition_check(self.root)
        self.assertIn("Archived team",msg.getvalue())
        with self.assertRaisesRegex(Stop,"Acquisition unproven"):
            check.acquisition_check(self.root,required=True)
        self.assertFalse(self.team.record.exists())

    def test_block_all_reports_before_any_audition_and_repair_once(self):
        calls=[]
        def reports(**task):
            calls.append(task["stage"])
            value=simulation.rehearsal(**task)
            if task["stage"]=="plan":
                value["jobs"][0]["role"]["deliverable"]="Compare people who have already arrived."
                value["summary"]="Acquire new people."
            return value
        with self.assertRaisesRegex(Stop,"Acquisition check failed"):
            self.team.advance(callback=reports)
        with self.assertRaisesRegex(Stop,"Acquisition check failed"):
            self.team.advance(callback=lambda **kwargs:self.fail("Reopened a rejected run."))
        self.assertNotIn("trial",calls)
        self.assertFalse(self.team.record.exists())

        def repaired(**task):
            if task["stage"]=="plan" and "repair" not in task["payload"]:
                return reports(**task)
            return simulation.rehearsal(**task)
        team=self.new()
        team.advance(callback=repaired)
        self.assertTrue(verified(team.read()))
        self.assertEqual(len(team.read()["repairs"]),1)

    def test_a_passing_internal_report_cannot_close_the_build(self):
        def wrong_work(**task):
            value=simulation.rehearsal(**task)
            if task["stage"]=="produce":
                value["asset"]="The business had 48 trial starts and five renewals."
            if task["stage"]=="review":
                return {"verdict":"pass","reason":"The table was correct."}
            return value
        with self.assertRaisesRegex(Stop,"Acquisition check failed"):
            self.team.advance(callback=wrong_work)
        self.assertFalse(self.team.record.exists())

    def test_handoff_requires_checks_and_the_exact_export(self):
        with redirect_stdout(StringIO()), patch("check.subprocess.run") as run:
            check.main(["start"],self.root)
            with self.assertRaises(Stop):
                check.main(["finish"],self.root)
            self.team.advance(callback=simulation.rehearsal)
            with self.assertRaises(Stop):
                check.main(["finish"],self.root)
            run.assert_not_called()
            self.team.report()
            check.main(["finish"],self.root)
            self.assertEqual(run.call_count,2)
            (self.team.folder/"J1.txt").write_text("A different message.")
            with self.assertRaises(Stop):
                check.main(["finish"],self.root)
            self.team.report()
            state=self.team.read()
            state.pop("acquisition")
            _seal(self.team.record,state)
            with self.assertRaises(Stop):
                check.main(["finish"],self.root)

    def test_practitioner_method_competes_and_only_findings_return(self):
        observed=[]
        def study(**task):
            observed.append(task)
            if task["stage"]=="research" and task["schema"]==practice.SCHEMA:
                self.assertTrue(practice.public_task(task))
                self.assertNotIn("Bellwick",encode(task))
                return evidence()
            if task["stage"]=="synthesize":
                return decision()
            reply=simulation.rehearsal(**task)
            if task["stage"]=="trial" and task["payload"]["instruction"]==decision()["instruction"]:
                # The generic fixture gives all trained methods identical work.
                # Give this one a distinct omission for the blind judge to find.
                closure=next(row for row in reply["answers"] if row["case"]=="C2")
                closure["answer"]="Pause the offer. Check the route before restarting."
            return reply
        self.team.advance(callback=study)
        state=self.team.read()
        self.assertTrue(verified(state))
        job=state["jobs"][0]
        self.assertEqual(job["audition"]["scores"]["practitioner"],82.5)
        self.assertEqual(job["audition"]["winner"],"specialist")
        self.assertEqual(sum(1 for item in observed if item["stage"]=="trial"),3)
        judge=next(t for t in observed if t["stage"]=="judge")
        self.assertNotIn("Lee Jones",encode(judge))
        self.assertNotIn(decision()["instruction"],encode(judge))
        page=self.team.report().read_text()
        self.assertIn("04:19 to 05:10",page)
        self.assertIn("Lee Jones",page)
        prior=self.new().current()["setup"]["practice_lessons"]
        self.assertEqual(len(prior),1)
        self.assertIn("Handling of interrupted visits is missing.",prior[0]["text"])
        self.assertNotIn("Lee Jones",encode(prior))
        self.assertNotIn("answers",encode(prior))

    def test_outreach_can_qualify_without_customer_records_or_tracking(self):
        import crew
        from icarus import drill
        calls=[]
        def respond(**task):
            calls.append(task)
            return simulation.rehearsal(**task)
        self.team.advance(callback=respond)
        check_input=next(t for t in calls if t["stage"]=="acquisition_review")
        self.assertNotIn("measurement",check_input["schema"]["properties"])
        self.assertIn("invitation",check_input["schema"]["properties"])
        for t in calls:
            if t["stage"] in ("produce","review","acquisition_review"):
                self.assertNotIn("retention",t["instructions"].lower())
                self.assertNotIn("billing",t["instructions"].lower())
        self.assertTrue(verified(self.team.read()))
        self.assertFalse(any("cohort" in c for c in drill.stress_test(self.team.read()).values()))
        with redirect_stdout(StringIO()) as log:
            crew.main(["qualify"],self.root)
        self.assertIn("Team.html",log.getvalue())
        self.assertFalse((self.team.folder/"qualification").exists())
