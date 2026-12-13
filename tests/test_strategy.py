"""Offline tests of evidence separation, resource tradeoffs and independent decisions."""
import contextlib
import io
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import crew
from icarus import lead, strategy
from icarus.evidence import Stop, read
from icarus.runner import put
from icarus.session import Session, _seal

PROFILE=dict(phase="prelaunch",decision_context="Private objective",public_question="Public scope")
FACTS=dict(sources=[dict(url=f"https://test.example/{i}",claim=f"Observation {i}",market="Test",
                         published="unknown") for i in range(2)], gaps="Resource limits unknown.")
CAPS=dict(cash=None,hours=None)
REVIEW=dict(approved=True, reason="Scope fits", objection="Access uncertain", change="Check before use")


def proposal():
    def option(name,first,base,cash,hours):
        return dict(name=name, mechanism="Try here", evidence=["S1","S2"], basis="Scenario",
                    uncertainty="Initial access",cash=cash,hours=hours,first_hours=first,low=0,
                    base=base,high=base*2,confidence="low",repeat="If returns persist")
    return dict(routes=[option("A",6,40,20,2),option("B",2,8,0,6)],
                pick="A",why="More starts",fastest="B",efficient="A",fallback="B",
                switch="Reassess below 8",steps=["First test"],
                resources=[dict(item="Time",amount="Two",purpose="Access",needed_by="Day 1",if_missing="B")],
                encounter="Try it",path="Proceed",measure="First action",scale="Above 40",stop="Below 8")


class StrategyTests(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        (self.root/"private").mkdir()
        put(self.root/"private"/"launch.json",PROFILE)
        put(self.root/"facts",FACTS)
        self.sources=lead.findings(FACTS)["sources"]

    def cli(self,*args):
        with contextlib.redirect_stdout(io.StringIO()) as log:
            crew.main(args,root=self.root)
        return log.getvalue()

    def start(self,*args):
        self.cli("start","--assume-live","--fixed-study","--mission",str(self.root/"private"/"launch.json"),*args)
        key=read(self.root/"private"/"teams"/"current.json")["id"]
        return Session(self.root,key)

    def submit(self,s,output):
        task,=(s.folder/"requests").glob("*.json")
        p=read(task)
        put(self.root/"reply",dict(binding=p["binding"],output=output))
        return Session(self.root,s.run).decide(files=[self.root/"reply"])

    def test_null_and_zero_are_different_and_failures_are_closed(self):
        plan=proposal()
        self.assertIsNone(strategy.assess(plan,self.sources,CAPS)[0]["feasible"])
        with self.assertRaises(Stop):
            strategy.assess(plan,self.sources,dict(cash=0,hours=None))
        s=self.start("--cash","0","--minutes","360","--evidence",str(self.root/"facts"))
        self.assertEqual(s.current()["setup"]["adaptive"]["strategy"],dict(cash=0,hours=6))
        for _ in range(3):
            state,_=self.submit(s,plan)
        self.assertEqual(state["status"],"Needs revision")
        self.assertFalse(state["history"][-1]["review"]["approved"])
        self.assertEqual(lead.verify_run(s),state)

    def test_no_fictional_evidence_empty_asks_or_infeasible_fallback(self):
        for mutation in ("citation","fastest","resource","identical","infeasible","name"):
            p=proposal()
            if mutation=="citation": p["routes"][1]["evidence"]=["S9"]
            if mutation=="fastest": p["fastest"]="A"
            if mutation=="resource": p["resources"]=[]
            if mutation=="identical": p["fallback"]="A"
            if mutation=="infeasible": p["routes"][1].update(base=0)
            if mutation=="name": p["pick"]="unknown"
            with self.subTest(mutation=mutation),self.assertRaises(Stop):
                strategy.assess(p,self.sources,CAPS)

    def test_reject_revise_review_restart_no_live_operations(self):
        s=self.start("--evidence",str(self.root/"facts"))
        state,files=self.submit(s,proposal())
        self.assertEqual(read(files[0])["stage"],"strategy_review")
        self.assertEqual(read(files[0])["payload"]["rows"][0]["cost_per_start"],0.5)
        state,files=self.submit(s,dict(REVIEW,approved=False))
        self.assertEqual(read(files[0])["payload"]["previous"]["review"]["objection"],REVIEW["objection"])
        self.submit(s,dict(proposal(),why="Revised"))
        state,files=self.submit(s,REVIEW)
        self.assertEqual((state["status"],files),("Reviewed plan",[]))
        self.assertIn("Verified planning record",self.cli("qualify"))
        self.assertIn("Revised",(s.folder/"Team.html").read_text())
        self.assertFalse((s.folder/"observe.json").exists())
        for cmd in [("send","A","--sender","test"),("observe",str(self.root/"facts"))]:
            with self.assertRaises(Stop):
                self.cli(*cmd)
        state["history"][-1]["plan"]["pick"]="B"
        _seal(s.folder/"lead.json",state)
        with self.assertRaises(Stop):
            lead.verify_run(s)

    def test_research_is_public_only_deduplicated_and_replayable(self):
        s=self.start()
        setup=s.current()["setup"]
        files=[]
        for idx,f in enumerate(sorted((s.folder/"requests").glob("*.json"))):
            q=read(f)
            self.assertEqual(q["stage"],"research")
            token=q.pop("binding")
            self.assertNotIn(PROFILE["decision_context"],str(q))
            self.assertTrue(lead.permitted_search(setup,q))
            q["payload"]["assignment"]+=" more"
            self.assertFalse(lead.permitted_search(setup,q))
            reply=deepcopy(FACTS)
            if idx:
                reply["sources"][0]["url"]+="#same"
            packet=dict(binding=token,output=reply,operations=1,
                        urls=[r["url"] for r in reply["sources"]])
            files.append(self.root/f"packet-{idx}")
            put(files[-1],packet)
        self.assertEqual(len(files),4)
        with self.assertRaises(Stop):
            s.decide(files=files[:1])
        state,requests=s.decide(files=files)
        self.assertEqual(len(state["sources"]),2)
        self.assertEqual(read(requests[0])["stage"],"strategy")
        self.assertEqual(read(requests[0])["payload"]["goal"],PROFILE["decision_context"])
        self.submit(s,proposal())
        state,_=self.submit(s,REVIEW)
        self.assertEqual(lead.verify_run(s),state)
        put(self.root/"private"/"launch.json",dict(PROFILE,decision_context="Different"))
        with self.assertRaises(Stop):
            lead.verify_run(s)

    def test_non_evidence_cannot_generate_winner(self):
        put(self.root/"empty",dict(sources=[],gaps="Unavailable"))
        s=self.start("--evidence",str(self.root/"empty"))
        self.assertEqual(lead.verify_run(s)["status"],"Insufficient evidence")
        self.assertFalse(list((s.folder/"requests").glob("*.json")))

    def test_api_path_uses_same_private_decision_and_public_scopes(self):
        queue=[]
        def ask(stage,**kwargs):
            queue.append(stage)
            if stage=="research":
                self.assertNotIn(PROFILE["decision_context"],str(kwargs))
                return FACTS
            return proposal() if stage=="strategy" else REVIEW
        s=Session.new(self.root,PROFILE,None,dict(minutes=0,cash=0),"API",
                      adaptive=dict(strategy=CAPS,model="test",calls=6))
        state,_=s.decide(callback=ask)
        self.assertEqual(queue,["research"]*4+["strategy","strategy_review"])
        self.assertEqual(lead.verify_run(s),state)

    def test_closed_sources_cannot_multiply_with_fragments(self):
        facts=deepcopy(FACTS)
        facts["sources"][1]["url"]=facts["sources"][0]["url"]+"#details"
        put(self.root/"aliases",facts)
        s=self.start("--evidence",str(self.root/"aliases"))
        self.assertEqual(lead.verify_run(s)["status"],"Insufficient evidence")

    def test_revision_scope_includes_real_limits_and_permits_hold(self):
        p=proposal()
        p.update(fastest="B",pick="B",efficient="B",fallback="A")
        limits=dict(cash=0,hours=None)
        for key in ["fallback","efficient"]:
            q=dict(p,fallback="Hold")
            q[key]="A"
            with self.assertRaises(Stop):
                strategy.assess(q,self.sources,limits)
        rows=strategy.assess(dict(p,fallback="Hold"),self.sources,limits)
        self.assertFalse(rows[0]["feasible"])

    def test_repeatability_goes_to_reviewer_even_if_week_one_numbers_lose(self):
        p=proposal()
        p["routes"][1].update(high=100,base=50,hours=1,repeat="Single occasion")
        s=self.start("--evidence",str(self.root/"facts"))
        _,files=self.submit(s,p)
        review=read(files[0])
        self.assertEqual(review["stage"],"strategy_review")
        self.assertEqual(review["payload"]["rows"][0]["dominated_by"],["B"])
        self.assertIn("repeatability",review["instructions"])

    def test_upgrade_preserves_separate_prelaunch_record(self):
        before=Session.new(self.root,PROFILE,None,dict(cash=0,minutes=30),"ChatGPT")
        (before.home/"rehearsal.json").unlink()
        s=self.start("--evidence",str(self.root/"facts"))
        self.assertEqual(read(s.home/"rehearsal.json")["id"],before.run)
        self.assertNotEqual(before.run,s.run)
