"""Check continuity and action boundaries with unrelated fictional products."""
import contextlib
import io
from pathlib import Path
import tempfile
import unittest

import crew
from icarus import lead, office
from icarus.evidence import read, Stop
from icarus.runner import put
from icarus.session import Session

REVIEW=dict(approved=True,reason="Sound first test",objection="Sparse evidence",change="Use a smaller cohort")
FACTS=dict(sources=[dict(url="https://example.org/study",market="Local",published="unknown",
                         claim="The space welcomes beginners.")],gaps="Access to be confirmed")
def plan(name="Short lessons"):
    item=dict(name=name,audience="Beginners",execution="Introduction",why="Requested",
              sources=["S1"],timing="This week",first_usd=4,later_usd=6,hours=1,
              economics="Small cap",release="After independent signups",stop="No signups")
    return dict(recommendation="Give a lesson.",reasoning="Demand",experiments=[item],
                resources=[],alternatives="Workshops",risks="No interest",learning="First action",reinvestment="Later")


def step(action="attempt",name="Short lessons",cash=4,room="Main",release=""):
    move=dict(title="Open class",action=action,reason="The venue is available.",cash=cash,
              minutes=0 if action in ("stop","replan") else 10,
              evidence=["S1"],audience="Beginners",route=room,access="One booking in "+room,
              asset="Join a lesson in "+room,path="Register",signal="New students",
              assignment=dict(role="Instructor",question="How to introduce the class?",
                              deliverable="Opening",learn=False,topic=""))
    return dict(move=move,experiment=name,release=release,alternative="Find another venue.")


class OfficeTests(unittest.TestCase):
    def setUp(self):
        td=tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.root=Path(td.name)
        self.product=self.root/"brief.json"
        self.facts=self.root/"facts.json"
        put(self.facts,FACTS)

    def start(self,phase="prelaunch",inputs=None):
        put(self.product,dict(phase=phase,decision_context="Teach new people a language",public_question="Classes"))
        extra=[]
        if inputs is not None:
            put(self.root/"inputs",inputs)
            extra=["--inputs",str(self.root/"inputs")]
        with contextlib.redirect_stdout(io.StringIO()):
            crew.main(["start","--operate","--evidence",str(self.facts),
                       "--mission",str(self.product),"--cash","10",*extra],root=self.root)
        s=Session(self.root,read(self.root/"private"/"teams"/"current.json")["id"])
        self.folder=s.folder
        self.session=lambda:Session(self.root,s.run)
        self.reply("portfolio",plan())
        self.reply("portfolio_review",REVIEW)

    def request(self):
        q,=list((self.folder/"requests").glob("*.json"))
        return read(q)

    def reply(self,stage,out):
        task=self.request()
        self.assertEqual(stage,task["stage"])
        f=self.root/"answer"
        put(f,dict(binding=task["binding"],output=out))
        return self.session().decide(files=[f])[0]

    def review(self,approve=True):
        ask=self.request()["payload"]
        m=ask["move"]
        out=dict(approved=approve,reason="Independent decision",claim=FACTS["sources"][0]["claim"],
                 source="S1",invitation=m["asset"],route=m["route"],path=m["path"],access=m["access"])
        if m["action"]=="stop":
            out.update(invitation="",route="",path="")
        return self.reply("field_review",out)

    def event(self,**output):
        request=read(self.folder/"observe.json")
        return self.session().decide(observation=dict(binding=request["binding"],output=output))[0]

    def test_free_paid_observations_match_direct_and_delegated_work(self):
        from icarus.free import ads
        data = ads.demo()
        data.pop("archive")
        result = ads.run(data)
        direct = result["report"]["paid"]
        job, = result["brief"]["jobs"]
        self.start(inputs={"paid":job["data"]})
        decision = step("consult",cash=0)
        decision["move"]["assignment"].update(role="paid",question=job["question"])
        self.reply("operate",decision)
        delegated = self.request()["payload"]["history"][0]["expert"]
        for key in ("finding","challenge","artifacts"):
            self.assertEqual(delegated[key],direct[key])

    def test_delegated_search_copy_uses_selected_reference_only(self):
        from icarus.methods import documents
        self.start()
        job=step("consult",cash=0)
        job["move"]["assignment"].update(role="search_copy",deliverable="Lesson page title")
        self.reply("operate",job)
        task=self.request()
        self.assertEqual(task["stage"],"search_copy_specialist")
        self.assertEqual(task["payload"]["method_documents"],documents("search_copy"))
        self.reply(task["stage"],dict(finding="Use a beginner title.",work="Learn your first phrase.",
                                      challenge=False,source_ids=["S1"]))
        ctx=self.request()["payload"]
        self.assertEqual(ctx["history"][0]["expert"]["writer"],"library")
        self.assertNotIn("method_documents",str(ctx))
        self.reply("operate",step())
        result=self.review()
        self.assertEqual(result,lead.verify_run(self.session()))
        self.assertEqual(result["work"]["budget"]["spent"],0)

    def test_delegate_registered_job_with_private_inputs_and_initial_funds_only(self):
        self.start(inputs={"paid":{"destination":"https://example.org/try","platform":"Test feed"},
                           "social":{"voice":"private social voice"}})
        self.assertIn("paid",self.request()["payload"]["operators"])
        self.assertNotIn("private social voice",str(self.request()))
        job=step("consult",cash=0)
        job["move"]["assignment"].update(role="paid",deliverable="Prepare one capped test")
        self.reply("operate",job)
        q=self.request()
        self.assertEqual(q["stage"],"paid_campaign")
        self.assertNotIn("private social voice",str(q))
        self.assertEqual(q["payload"]["conditions"]["max_total_cents"],400)
        self.assertEqual(q["payload"]["setup"]["platform"],"Test feed")
        self.reply("paid_campaign",dict(platform="Test feed",settings="Invite local adult learners.",
            headline="Learn your first phrase",copy="Take a short beginner lesson.",call_to_action="Start",
            reason="The space welcomes beginners.",access="Verify the listing and signup link.",
            stop="Pause after one day without students.",reversal="Disable the listing.",
            source_ids=["S1"],production="Use the approved class logo.",
            attribution="Count new attendees once.",setup_minutes=8,checkpoint_day=1,
            minimum_starts=1,days=2,daily_cents=200))
        worker=self.request()["payload"]["history"][0]["expert"]
        self.assertEqual(worker["role"],"paid")
        self.assertIn("Learn your first phrase",worker["artifacts"][0]["body"])
        self.reply("operate",step())
        result=self.review()
        self.assertEqual(result,lead.verify_run(self.session()))
        self.assertEqual(result["work"]["budget"]["spent"],0)
        self.assertEqual(result["pending"]["kind"],"decision")
        self.assertIn("Learn your first phrase",(self.folder/"Team.html").read_text())

    def test_research_worker_founder_denial_reassignment_and_no_autosend(self):
        self.start()
        self.assertEqual(self.request()["payload"]["plan"],plan())
        self.reply("operate",step("consult",cash=0))
        self.reply("specialist",dict(challenge=True,finding="Consider access",work="Try one lesson.",source_ids=["S1"]))
        self.assertTrue(self.request()["payload"]["history"][0]["expert"]["challenge"])
        self.reply("operate",step())
        first=self.review()
        self.assertEqual(first,lead.verify_run(self.session()))
        self.assertEqual(first["pending"]["kind"],"decision")
        self.assertEqual(first["work"]["budget"]["spent"],0)
        with self.assertRaises(Stop):
            self.event(status="observed",cash=1,minutes=1,detail="Attendance",reference="early")
        self.event(verdict="decline",detail="No access to Main")
        self.assertIn("No access to Main",str(self.request()["payload"]["history"]))
        self.assertFalse((self.folder/"observe.json").exists())
        self.reply("operate",step(room="Library"))
        second=self.review()
        with self.assertRaises(Stop):
            self.session().decide(observation=dict(binding=first["pending"]["binding"],
                                                    output=dict(verdict="approve",detail="stale")))
        approved=self.event(verdict="approve",detail="Private trial")
        self.assertNotEqual(second["pending"]["binding"],approved["pending"]["binding"])
        self.assertEqual(approved["work"]["budget"]["held"],4)
        self.assertEqual(approved["work"]["budget"]["spent"],0)
        with self.assertRaises(Stop):
            office.claim(self.session(),approved["pending"]["binding"])
        self.event(status="blocked",detail="Room closed",minutes=5,cash=0,reference="gate")
        ctx=self.request()["payload"]
        self.assertEqual(ctx["budget"]["minutes"],45)
        self.assertEqual(ctx["budget"]["held"],0)
        self.assertEqual(ctx["history"][-1]["observation"]["status"],"blocked")

    def test_operating_requires_grant_and_single_claim_and_bound_receipt(self):
        self.start("operating")
        self.reply("operate",step())
        first=self.review()
        with self.assertRaises(Stop):
            office.claim(self.session(),first["pending"]["binding"])
        do=self.event(verdict="approve",detail="Only this class")
        key=do["pending"]["binding"]
        receipt=dict(status="observed",detail="Two attendees",minutes=7,cash=3,reference="gate-1")
        with self.assertRaises(Stop):
            self.event(**receipt)
        self.assertEqual(office.claim(self.session(),key),do["pending"])
        with self.assertRaises(Stop):
            office.claim(self.session(),key)
        for values in (dict(cash=5),dict(minutes=11),dict(reference="")):
            with self.assertRaises(Stop):
                self.event(**dict(receipt,**values))
        self.event(**receipt)
        self.assertEqual(self.request()["payload"]["budget"]["spent"],3)
        self.reply("operate",step(room="Studio",cash=7,release="Two attended"))
        self.review()
        state=self.event(verdict="approve",detail="Second class")
        office.claim(self.session(),state["pending"]["binding"])
        with self.assertRaises(Stop):
            self.event(**receipt)
        self.event(**dict(receipt,status="unknown",reference="second"))
        self.assertEqual(self.request()["payload"]["budget"]["held"],7)
        self.reply("operate",step("stop",name="",cash=0))
        last=self.review()
        self.assertEqual(last,lead.verify_run(self.session()))

    def test_reject_drift_conditional_overspend_and_unreviewed_work(self):
        self.start()
        for choice in (step(name="Founder mentioned this"),step(cash=5,release="Projected"),step("consult",cash=1)):
            self.reply("operate",choice)
            self.assertEqual(self.request()["stage"],"operate")
            self.assertFalse(self.request()["payload"]["history"][-1]["review"]["approved"])
        self.reply("operate",step(room="Alternate"))
        self.review(False)
        self.assertFalse((self.folder/"observe.json").exists())
        self.assertEqual(self.request()["stage"],"operate")

    def test_replan_needs_review_and_subtracts_cost_of_prior_actions(self):
        self.start()
        self.reply("operate",step())
        self.review()
        self.event(verdict="approve",detail="Approved")
        self.event(status="observed",cash=3,minutes=5,detail="Test finished",reference="report")
        self.reply("operate",step("replan",name="",cash=0))
        self.assertEqual(self.request()["payload"]["limits"]["cash"],7)
        self.reply("revise_plan",plan("Over budget"))
        self.assertEqual(self.request()["stage"],"operate")
        self.reply("operate",step("replan",name="",cash=0))
        p=plan("New choice")
        p["experiments"][0]["later_usd"]=3
        self.reply("revise_plan",p)
        self.reply("portfolio_review",REVIEW)
        self.assertEqual(self.request()["payload"]["plan"],p)
        self.assertEqual(self.request()["payload"]["budget"]["spent"],3)
        self.reply("operate",step(name="New choice",cash=5,room="Garden",release="Old plan finished"))
        self.assertEqual(self.request()["stage"],"operate")
        self.assertIn("Conditional funds",self.request()["payload"]["history"][-1]["review"]["reason"])

    def test_withheld_rows_cannot_support_a_decision(self):
        facts=dict(FACTS,sources=FACTS["sources"]+[
            dict(FACTS["sources"][0],url="https://example.org/private",claim="Do not share this")])
        put(self.facts,facts)
        self.start(inputs={"creators":{"candidates":[dict(name="Private",source_id="S2",opted_out=True)]}})
        self.assertEqual([s["id"] for s in self.request()["payload"]["sources"]],["S1"])
        choose=step()
        choose["move"]["evidence"]=["S2"]
        self.reply("operate",choose)
        self.assertEqual(self.request()["stage"],"operate")
        self.assertFalse(self.request()["payload"]["history"][-1]["review"]["approved"])

    def test_altered_grant_or_changed_mission_cannot_advance(self):
        self.start()
        self.reply("operate",step())
        first=self.review()
        path=self.folder/"observe.json"
        put(path,dict(first["pending"],amount=200))
        with self.assertRaises(Stop):
            self.event(verdict="approve",detail="Different cost")
        self.session().decide()
        self.assertEqual(read(path),first["pending"])
        put(self.product,{"phase":"operating"})
        with self.assertRaises(Stop):
            self.event(verdict="approve",detail="Changed phase")

    def test_one_public_product_runs_to_decision_without_operator_assignments(self):
        from unittest.mock import patch
        put(self.facts,FACTS)
        visits=[]
        def reply(**task):
            stage=task["stage"]
            visits.append(stage)
            if stage=="portfolio":
                return plan()
            if stage=="portfolio_review":
                return REVIEW
            if stage=="operate":
                return step()
            if stage=="field_review":
                m=task["payload"]["move"]
                return dict(approved=True,reason="Achievable",source="S1",claim=FACTS["sources"][0]["claim"],
                            route=m["route"],path=m["path"],invitation=m["asset"],access=m["access"])
            self.fail(stage)
        with contextlib.redirect_stdout(io.StringIO()),patch("icarus.meter.Provider") as provider:
            provider.return_value.request.side_effect=reply
            crew.main(["live","--public-product","Conversational language lessons","--evidence",str(self.facts),
                       "--cash","10","--model","test","--allow-calls","4"],root=self.root)
            app=Session(self.root,read(self.root/"private"/"teams"/"current.json")["id"])
            saved=lead.verify_run(app)
            self.assertEqual(saved["pending"]["kind"],"decision")
            self.assertEqual(saved["pending"]["mode"],"prelaunch")
            crew.main(["decision",saved["pending"]["binding"],"approve","--detail","Rehearsal only"],root=self.root)
            self.assertEqual(lead.verify_run(app)["pending"]["kind"],"receipt")
            self.assertEqual(visits,["portfolio","portfolio_review","operate","field_review"])

    def test_private_data_cannot_enter_public_worker_questions(self):
        from icarus import practice
        self.start()
        setup=self.session().current()["setup"]
        setup["adaptive"]["closed"]=False
        task=practice.research(practice.TOPICS[0],setup["created"])
        self.assertTrue(lead.permitted_search(setup,task))
        task["payload"]["assignment"]+=" "+setup["profile"]["decision_context"]
        self.assertFalse(lead.permitted_search(setup,task))
        for lens in lead.LENSES:
            task=lead.search(setup,lens)
            self.assertTrue(lead.permitted_search(setup,task))
            self.assertNotIn(setup["profile"]["decision_context"],str(task))
            task["payload"]["assignment"]+=" "+setup["profile"]["decision_context"]
            self.assertFalse(lead.permitted_search(setup,task))

    def test_worker_assignment_length_does_not_choose_a_medium(self):
        from icarus import expert
        public=[]
        def answer(stage, **q):
            if stage=="research":
                public.append(q["payload"]["assignment"])
                return {"sources":[]}
            self.assertEqual(stage,"specialist")
            return dict(finding="Test first",challenge=False,work="Draft completed.",source_ids=[])
        ctx=dict(goal="Fill a class",history=[],remaining={},sources=[],gaps="Unknown",plan=plan())
        task=dict(role="Tutor",question="What fits?",deliverable="A short checklist",
                  topic="conversion copy",learn=True)
        expert.consult(answer,ctx,task,"2026-12-01")
        self.assertEqual(public,["Find firsthand practitioner methods for conversion copy."])
