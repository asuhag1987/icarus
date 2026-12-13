"""Boundary and restart tests. The callback is a test double, never the lead policy."""
import contextlib
from copy import deepcopy
import io
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import crew
from icarus.evidence import read, Stop
from icarus.lead import latest_attempt, verify_run
from icarus.runner import put
from icarus.session import Session, _load


PROFILE=dict(phase="prelaunch",decision_context="Private objective",public_question="Public question")
FACTS=dict(sources=[dict(url=f"https://x.example/{i}",claim=f"Rule {i}",market="Test group",
                         published="unknown") for i in range(2)],gaps="No confirmed audience")
EMPTY=dict(role="",question="",deliverable="",topic="",learn=False)


def decision(action="attempt",key="x",minutes=6,cash=0):
    return dict(action=action, reason="Evidence changed.",title="Check "+key,assignment=dict(EMPTY),
                audience="Test group",asset="Test message "+key,route="Test route "+key,
                path="Try it here",access="Pending",signal="Arrivals",evidence=["S1"],
                minutes=minutes if action!="stop" else 0,cash=cash)


def approval(task):
    move=task["payload"]["move"]
    trial=move["action"]=="attempt"
    return dict(approved=True,reason="Reviewed",source="S1",claim="Rule 0",
                invitation=move["asset"] if trial else "",access=move["access"],
                route=move["route"] if trial else "",path=move["path"] if trial else "")


class Lead(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.mission=self.root/"private/mission.json"
        self.mission.parent.mkdir()
        put(self.mission,PROFILE)
        put(self.root/"facts",FACTS)

    def new(self,**opts):
        return Session.new(self.root,PROFILE,None,dict(minutes=20,cash=5),"ChatGPT",
                           mission=self.mission,adaptive=dict(seed=FACTS,**opts))

    def cli(self,*args):
        text=io.StringIO()
        with contextlib.redirect_stdout(text):
            crew.main(args,root=self.root)
        return text.getvalue()

    def reply(self,session,value):
        task=read(next((session.folder/"requests").glob("*.json")))
        packet=dict(binding=task["binding"],output=value(task) if callable(value) else value)
        put(self.root/"reply",packet)
        return session.decide(files=[self.root/"reply"])

    def submit(self,session,move):
        self.reply(session,move)
        return self.reply(session,approval)[0]

    def observation(self,s,status="blocked",minutes=2,cash=0):
        return dict(binding=read(s.folder/"observe.json")["binding"],
                    output=dict(status=status,detail="Independent fact.",minutes=minutes,cash=cash))

    def test_restarts_change_assignments_and_check_exact_assets(self):
        s=self.new()
        s.decide()
        x=self.submit(s,decision())
        self.assertEqual(x["remaining"]["minutes"],14)
        event=self.observation(s)
        s=Session(self.root,s.run)
        state,requests=s.decide(observation=event)
        self.assertEqual(state["remaining"]["minutes"],18)
        self.assertEqual(read(requests[0])["payload"]["history"][-1]["observation"],event["output"])
        with self.assertRaises(Stop):
            s.decide(observation=event)
        ask=decision("consult",minutes=1)
        ask['assignment'].update(role="Inspector",question="Which works?",deliverable="Proof")
        self.reply(s,ask)
        _,queued=self.reply(s,dict(finding="A dependency changed.",challenge=True,
                                  work="Alternate work.",source_ids=["S2"]))
        self.assertTrue(read(queued[0])["payload"]["history"][-1]["expert"]["challenge"])
        self.submit(s,decision(key="y",minutes=4))
        s.decide(observation=self.observation(s,"accepted",minutes=3))
        self.submit(s,decision("stop"))
        result=verify_run(s)
        self.assertEqual(result["remaining"],dict(cash=5,minutes=14))
        self.assertEqual(latest_attempt(result)["move"]["route"],"Test route y")
        self.assertFalse(s.record.exists())
        self.assertIn("Stopped",self.cli("qualify"))
        (s.folder/"Move-3.txt").write_text("Changed")
        with self.assertRaises(Stop):
            verify_run(s)

    def test_unconfirmed_reserves_full_cost_overruns_and_repeat_are_refused(self):
        s=self.new(turns=4)
        s.decide()
        self.submit(s,decision(cash=4.80))
        with self.assertRaises(Stop):
            s.decide(observation=self.observation(s,"accepted",7))
        with self.assertRaises(Stop):
            s.decide(observation=self.observation(s,"accepted",1,5))
        state,_=s.decide(observation=self.observation(s,"unknown"))
        self.assertEqual(state["remaining"],dict(minutes=14,cash=0.20))
        for move in (decision(),decision(key="new",cash=0.21),decision(key="next",minutes=15)):
            state,_=self.reply(s,move)
            self.assertFalse(state["history"][-1]["review"]["approved"])
        self.assertEqual(state["status"],"Decision limit")
        self.assertIsNone(latest_attempt(verify_run(s)))

    def test_closed_cannot_research_or_pay_and_stop_is_not_success(self):
        s=self.new()
        s.decide()
        d=decision("research")
        d["assignment"]["topic"]="access"
        state,tasks=self.reply(s,d)
        self.assertFalse(state["history"][-1]["review"]["approved"])
        self.assertEqual(read(tasks[0])["stage"],"decide")
        self.submit(s,decision("stop"))
        self.assertIsNone(latest_attempt(verify_run(s)))
        with self.assertRaises(Stop):
            self.cli("preview","J1","--sender","person@example.com")

    def test_cli_default_and_no_premature_credit(self):
        self.assertIn("Awaiting reply",self.cli("start","--evidence",str(self.root/"facts")))
        with self.assertRaises(Stop):
            self.cli("start","--count","3")
        with self.assertRaises(Stop):
            self.cli("qualify")
        put(self.mission,dict(PROFILE,decision_context="Changed"))
        with self.assertRaises(Stop):
            self.cli("pending")

    def test_denial_has_no_preassigned_next_action(self):
        s=self.new()
        s.decide()
        self.submit(s,decision())
        result,files=s.decide(observation=self.observation(s))
        self.assertEqual(len(result["history"]),1)
        task=read(files[0])
        self.assertEqual(task["stage"],"decide")
        self.assertNotIn("next_action",str(task["payload"]))
        self.assertNotIn("count",task["payload"])
        self.assertNotIn("fallback",task["payload"])

    def test_model_controls_research_timing_but_no_private_query_runs(self):
        s=Session.new(self.root,PROFILE,None,dict(minutes=10,cash=0),"API",
                      adaptive=dict(model="mock",calls=9))
        seen=[]
        def provider(**task):
            seen.append(task["stage"])
            if task["stage"]=="research":
                self.assertNotIn("Private",str(task))
                self.assertEqual(task["payload"]["assignment"],PROFILE["public_question"])
                facts=deepcopy(FACTS)
                if len(seen)>1:
                    for row in facts["sources"]:
                        row["url"]+="/fresh"
                return facts
            if task["stage"]=="field_review":
                return approval(task)
            if not task["payload"]["history"]:
                d=decision("research",minutes=1)
                d["assignment"].update(question="Private detail",topic="access")
                return d
            return decision("stop")
        state,_=s.decide(callback=provider)
        self.assertEqual(seen,["research","decide","research","decide","field_review"])
        self.assertEqual(len(state["sources"]),4)
        self.assertEqual(verify_run(s),state)

    def test_scarce_evidence_can_prompt_further_inquiry(self):
        for rows in ([], FACTS["sources"][:1]):
            s=Session.new(self.root,PROFILE,None,dict(minutes=10,cash=0),"ChatGPT")
            _,files=s.decide()
            task=read(files[0])
            put(self.root/"answer",dict(binding=task["binding"],operations=1,
                urls=[r["url"] for r in rows],output=dict(sources=rows,gaps="Evidence is thin.")))
            _,files=s.decide(files=[self.root/"answer"])
            context=read(files[0])["payload"]
            self.assertEqual(len(context["sources"]),len(rows))
            self.assertTrue(context["research_lenses"])

    def test_unsupported_specialist_does_not_block_a_new_decision(self):
        s=self.new()
        s.decide()
        req=decision("consult",minutes=2)
        req['assignment'].update(role="Independent",question="What changed?",deliverable="Finding")
        self.reply(s,req)
        state,tasks=self.reply(s,dict(finding="Wrong",challenge=False,
                                  work="No reference",source_ids=["S31"]))
        self.assertFalse(state["history"][0]["review"]["approved"])
        self.assertEqual(state["remaining"]["minutes"],18)
        self.assertEqual(read(tasks[0])["stage"],"decide")
        state,_=s.decide()
        self.assertEqual(len(state["history"]),1)

    def test_information_without_acceptance_never_verifies_delivery(self):
        s=self.new(turns=1)
        s.decide()
        self.submit(s,decision())
        s.decide(observation=self.observation(s,"observed"))
        self.assertIsNone(latest_attempt(verify_run(s)))

    def test_wrong_receipt_is_rejected_before_continuation(self):
        left=self.new()
        left.decide()
        self.submit(left,decision())
        event=self.observation(left)
        right=self.new()
        right.decide()
        self.submit(right,decision())
        with self.assertRaises(Stop):
            right.decide(observation=event)
        self.assertFalse((right.folder/"observations.json").exists())
        self.assertEqual(left.decide()[0]["pending"]["binding"],event["binding"])
