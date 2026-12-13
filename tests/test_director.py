"""An open research agenda, tested without a live provider, account or spend."""
import contextlib
from copy import deepcopy
import io
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import crew
from icarus import director, lead
from icarus.evidence import Stop,read,digest
from icarus.runner import put
from icarus.session import Session,_seal

PROFILE=dict(phase="prelaunch",decision_context="Confidential goal",public_question="Public market scope")
REVIEW=dict(approved=True,reason="Useful",objection="Limited exposure",change="Reassess")
def choose(*questions,action="investigate"):
    return dict(decision=action,reason="An uncertainty changes the first test.",questions=list(questions))

def research(n):
    return dict(sources=[dict(url=f"https://test.example/{n}",market="Study",published="unknown",
                              claim=f"Coverage changes after {n}.")],gaps="No cost information")

def plan():
    experiment=dict(name="First",audience="Audience",execution="Action",why="Evidence",
                    sources=[],timing="Day one",first_usd=2.5,later_usd=7.5,hours=1.5,
                    economics="Scenario",release="After the outcome",stop="No further access")
    return dict(recommendation="Proposal",reasoning="Rationale",experiments=[experiment],
                resources=[],alternatives="Second",risks="Uncertain",learning="Compare",reinvestment="Later")

class DirectorTests(TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.mission=self.root/"private"/"growth.json"
        self.mission.parent.mkdir()
        put(self.mission,PROFILE)

    def cli(self,*args):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            crew.main(args,root=self.root)
        return out.getvalue()

    def start(self,*args):
        self.cli("start","--assume-live","--solo","--mission",str(self.mission),"--cash","10",*args)
        return Session(self.root,read(self.root/"private"/"teams"/"current.json")["id"])

    def tasks(self,s):
        return [read(f) for f in sorted((s.folder/"requests").glob("*.json"))]

    def respond(self,s,*outputs):
        requests=self.tasks(s)
        self.assertEqual(len(requests),len(outputs))
        files=[]
        for i,(task,reply) in enumerate(zip(requests,outputs)):
            packet=dict(binding=task["binding"],output=reply)
            if task["stage"]=="research":
                packet.update(operations=1,urls=[r["url"] for r in reply["sources"]])
            files.append(self.root/str(i))
            put(files[-1],packet)
        return Session(self.root,s.run).decide(files=files)[0]

    def test_head_writes_questions_follows_up_and_can_stop_early(self):
        s=self.start()
        first,=self.tasks(s)
        self.assertEqual(first["stage"],"agenda")
        self.assertEqual(first["payload"]["sources"],[])
        self.assertNotIn("Confidential",str(first))
        self.respond(s,choose("Where do new people arrive?", "How long does it take?"))
        tasks=self.tasks(s)
        self.assertEqual(len(tasks),2)
        for q in tasks:
            self.assertEqual(q["stage"],"research")
            self.assertNotIn("Confidential",str(q))
            self.assertNotIn("monthly_usd_cap",str(q))
        self.respond(s,research(1),research(2))
        turn,=self.tasks(s)
        self.assertEqual(turn["stage"],"agenda")
        self.assertEqual(turn["payload"]["history"][0]["added"],["S1","S2"])
        self.respond(s,choose("What changes if coverage disappears?"))
        self.respond(s,research(2))
        self.respond(s,choose(action="propose"))
        final,=self.tasks(s)
        self.assertEqual(final["stage"],"portfolio")
        self.assertIn("Confidential",str(final["payload"]))
        self.assertEqual(len(final["payload"]["sources"]),2)
        p=plan()
        p["experiments"][0]["sources"]=["S1"]
        self.respond(s,p)
        state=self.respond(s,REVIEW)
        self.assertEqual(state["history"][0]["totals"]["held"],0)
        self.assertEqual(lead.verify_run(s),state)
        self.assertIn("Reviewed plan",self.cli("qualify"))
        with self.assertRaises(Stop):
            self.cli("send","one","--sender","name")
        state["history"][0]["totals"]["initial"]=0
        _seal(s.folder/"lead.json",state)
        with self.assertRaises(Stop):
            lead.verify_run(s)

    def test_can_skip_search_and_correct_after_challenge(self):
        s=self.start()
        self.respond(s,choose(action="propose"))
        self.assertEqual(self.tasks(s)[0]["stage"],"portfolio")
        p=plan()
        p["experiments"][0]["later_usd"]=7.51
        state=self.respond(s,p)
        self.assertFalse(state["history"][0]["review"]["approved"])
        self.respond(s,plan())
        self.respond(s,dict(REVIEW,approved=False,objection="Change cost"))
        task=self.tasks(s)[0]
        self.assertEqual(task["payload"]["previous"]["review"]["objection"],"Change cost")
        self.respond(s,dict(plan(),recommendation="Repair"))
        self.assertEqual(self.respond(s,REVIEW)["status"],"Reviewed plan")

    def test_closed_uses_supplied_material_and_no_web(self):
        put(self.root/"seed",research(1))
        s=self.start("--evidence",str(self.root/"seed"))
        final,=self.tasks(s)
        self.assertEqual(final["stage"],"portfolio")
        self.assertEqual(final["payload"]["sources"][0]["id"],"S1")
        with self.assertRaises(Stop):
            director.study(s.current()["setup"],"Where?")

    def test_duplicate_or_invalid_never_generates_web_work(self):
        s=self.start()
        self.respond(s,choose("https://test.example/page"))
        self.assertEqual(self.tasks(s)[0]["stage"],"agenda")
        state=self.respond(s,choose("Repeated?", "repeated?"))
        self.assertEqual(state["status"],"Held")
        self.assertFalse(self.tasks(s))

    def test_scope_bound_and_no_out_of_budget_questions(self):
        s=self.start("--questions","1")
        config=s.current()["setup"]
        q=director.study(config,"What is known?")
        self.assertFalse(lead.permitted_search(config,q))
        grant={digest(q)}
        self.assertTrue(lead.permitted_search(config,q,grant))
        self.assertFalse(lead.permitted_search(config,director.study(config,"Other?"),grant))
        for field in ("instructions","schema","stage","payload"):
            altered=deepcopy(q)
            altered[field]="changed"
            self.assertFalse(lead.permitted_search(config,altered,grant))
        self.respond(s,choose("A?","B?"))
        self.assertEqual(self.tasks(s)[0]["stage"],"agenda")
        self.respond(s,choose("One?"))
        self.respond(s,dict(sources=[],gaps="Unknown"))
        self.assertEqual(self.tasks(s)[0]["stage"],"portfolio")

    def test_unchanged_proposal_earns_fresh_review_and_keeps_public_brief(self):
        s=self.start()
        self.respond(s,choose(action="propose"))
        self.assertEqual(self.tasks(s)[0]["payload"]["brief"],PROFILE["public_question"])
        self.respond(s,plan())
        original=self.tasks(s)[0]
        self.respond(s,dict(REVIEW,reason=""))
        self.respond(s,plan())
        self.assertNotEqual(self.tasks(s)[0]["binding"],original["binding"])
        state=self.respond(s,REVIEW)
        self.assertEqual(lead.verify_run(s),state)

    def test_cannot_submit_private_brief_or_budget_as_public_question(self):
        s=self.start()
        config=s.current()["setup"]
        for value,text in ((123456.78,"$123,456.78"),(1000000,"1000000"),
                           (3000,"3k"),(15,PROFILE["decision_context"])):
            config["adaptive"]["strategy"]["cash"]=value
            with self.assertRaises(Stop):
                director.study(config,"What can we do about "+text+"?")

    def test_closed_url_aliases_do_not_multiply(self):
        src=research(1)
        src["sources"].append(dict(src["sources"][0],url="https://test.example/1#another"))
        put(self.root/"seed",src)
        s=self.start("--evidence",str(self.root/"seed"))
        self.assertEqual(len(self.tasks(s)[0]["payload"]["sources"]),1)

    def test_long_investigation_preserves_citation_ids(self):
        sources=[dict(research(i)["sources"][0],id=f"S{i}",claim="x"*900) for i in range(144)]
        task=director.agenda(self.start().current()["setup"],[],sources)
        self.assertTrue(task["payload"]["abridged"])
        self.assertEqual([s["id"] for s in task["payload"]["sources"]],[s["id"] for s in sources])
        self.assertEqual(len(sources[0]["claim"]),900)

    def test_offline_provider_path_replays_after_live_style_followup(self):
        from unittest.mock import patch
        s=Session.new(self.root,PROFILE,None,dict(cash=0,minutes=0),"API",mission=self.mission,
                      adaptive=dict(strategy=dict(cash=90,hours=None),autonomous=True,
                                    model="fake",calls=7))
        calls=[]
        def ask(**task):
            calls.append(task["stage"])
            if task["stage"]=="research":
                self.assertNotIn(PROFILE["decision_context"],str(task))
                return research(len(calls))
            if task["stage"]=="agenda":
                if not task["payload"]["history"]:
                    return choose("How fast?")
                if len(task["payload"]["sources"])==1:
                    return choose("What changed?")
                return choose(action="propose")
            if task["stage"]=="portfolio":
                return plan()
            return REVIEW
        with patch("icarus.meter.Provider") as provider:
            provider.return_value.request.side_effect=ask
            state,_=s.decide()
        self.assertEqual(calls,["agenda","research","agenda","research","agenda","portfolio","portfolio_review"])
        self.assertEqual(lead.verify_run(s),state)

    def monthly(self,*args):
        self.cli("start","--assume-live","--mission",str(self.mission),"--cash","10",*args)
        return Session(self.root,read(self.root/"private"/"teams"/"current.json")["id"])

    def test_independent_discovery_spends_one_slot_and_replays(self):
        s=self.monthly("--questions","2")
        task,=self.tasks(s)
        self.assertEqual(task["stage"],"research")
        self.assertEqual(task["payload"]["assignment"],"Public market scope\nResearch question\n"+director.SURVEY)
        self.assertNotIn("Confidential",str(task))
        self.respond(s,research(1))
        decision,=self.tasks(s)
        self.assertEqual(decision["payload"]["questions_left"],1)
        self.assertEqual(decision["payload"]["sources"][0]["id"],"S1")
        self.respond(s,choose("How rapidly does the best approach repeat?"))
        self.respond(s,research(2))
        final,=self.tasks(s)
        self.assertEqual(final["stage"],"portfolio")
        self.assertEqual([r["id"] for r in final["payload"]["sources"]],["S1","S2"])
        self.respond(s,plan())
        state=self.respond(s,REVIEW)
        self.assertEqual(lead.verify_run(s),state)
        self.assertEqual(sum(len(step["questions"]) for step in state["agenda"]),2)

    def test_single_question_works_even_if_scan_returns_nothing(self):
        s=self.monthly("--questions","1")
        self.respond(s,dict(sources=[],gaps="No useful evidence"))
        final,=self.tasks(s)
        self.assertEqual(final["stage"],"portfolio")
        self.assertEqual(final["payload"]["agenda"][0]["gaps"],"No useful evidence")

    def test_notes_do_not_steer_public_research_or_change_on_restart(self):
        notes=self.root/"founder.json"
        note=dict(date="2020-02-05",source="Meeting",claim="A private theory")
        put(notes,[note,dict(note,expires="2020-02-06",claim="Stale theory")])
        s=self.monthly("--notes",str(notes),"--questions","2")
        notes.unlink()
        for reply in (research(1),choose("Who else has tried?"),research(2)):
            self.assertNotIn("theory",str(self.tasks(s)))
            self.respond(s,reply)
        for reply in (plan(),REVIEW):
            self.assertEqual(self.tasks(s)[0]["payload"]["prior_hypotheses"],[note])
            self.respond(s,reply)
        lead.verify_run(s)

    def test_closed_study_never_schedules_discovery(self):
        put(self.root/"seed",research(1))
        s=self.monthly("--evidence",str(self.root/"seed"))
        self.assertEqual(self.tasks(s)[0]["stage"],"portfolio")
        self.assertNotIn("discovery",s.current()["setup"]["adaptive"])

    def test_parallel_searches_share_scope_but_have_independent_inputs(self):
        s=self.monthly("--questions","3")
        batch=self.tasks(s)
        self.assertEqual(len(batch),2)
        self.assertEqual({task["payload"]["assignment"] for task in batch},
                         {"Public market scope\nResearch question\n"+q
                          for q in (director.SURVEY,director.OUTSIDE)})
        for task in batch:
            self.assertEqual(set(task["payload"]),{"assignment","as_of"})
        self.respond(s,research(1),research(1))
        agenda,=self.tasks(s)
        self.assertEqual(agenda["payload"]["questions_left"],1)
        self.assertEqual(len(agenda["payload"]["sources"]),1)
        self.respond(s,choose(action="propose"))
        self.respond(s,plan())
        state=self.respond(s,REVIEW)
        self.assertEqual(lead.verify_run(s),state)

    def test_api_survey_grants_expire_before_follow_up(self):
        from unittest.mock import patch
        s=Session.new(self.root,PROFILE,None,dict(cash=0,minutes=0),"API",mission=self.mission,
                      adaptive=dict(strategy=dict(cash=90,hours=None),autonomous=True,
                                    discovery=True,model="mock",calls=7))
        searches=[]
        def ask(**task):
            if task["stage"]=="research":
                searches.append(task["payload"]["assignment"])
                return research(len(searches))
            if task["stage"]=="agenda":
                return choose("New question?") if len(searches)==2 else choose(action="propose")
            return plan() if task["stage"]=="portfolio" else REVIEW
        with patch("icarus.meter.Provider") as provider:
            provider.return_value.request.side_effect=ask
            state,_=s.decide()
        self.assertEqual(len(set(searches)),3)
        self.assertEqual(lead.verify_run(s),state)
