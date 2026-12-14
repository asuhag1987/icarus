"""End-to-end behavior with no account access and direct checks on every agent's input."""
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import crew
from icarus import simulation as sim
from icarus.evidence import Stop, read, encode
from icarus.runner import put
from icarus.session import Session, _load, _seal
from icarus.workforce import assemble, assess

LIMITS = dict(cash=100, minutes=120)


class Flow(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        network=patch("socket.socket.connect",side_effect=AssertionError("Offline only"))
        network.start()
        self.addCleanup(network.stop)

    def new(self,n=2,mode="ChatGPT",limits=LIMITS,profile=None):
        return Session.new(self.root,profile or sim.profile(),n,limits,mode,
                           created="2026-01-01T00:00:00Z")

    def response(self, request):
        r=read(request)
        v=sim.ask(r["stage"],r["instructions"],r["payload"],r["schema"])
        data=dict(binding=r["binding"],output=v)
        if r["stage"]=="research":
            data.update(operations=3,urls=[s["url"] for s in v["sources"]])
        path=self.root/request.name
        put(path,data)
        return path

    def test_manager_commands_cannot_fall_back_to_a_different_run(self):
        for args in (["start"], ["live", "--model", "mock", "--allow-calls", "10"],
                     ["start", "--fixed-study", "--operate"],
                     ["start", "--fixed-study", "--assume-live"],
                     ["start", "--fixed-study", "--public-product", "Fictional"],
                     ["decision", "key", "approve", "--detail", "yes"], ["claim", "key"],
                     ["observe", "record.json"]):
            with self.subTest(args=args), redirect_stderr(StringIO()), self.assertRaises(SystemExit) as result:
                crew.main(args,self.root)
            self.assertEqual(result.exception.code,2)
        self.assertFalse((self.root/"private").exists())

    def test_retired_sessions_cannot_start_or_resume(self):
        profile=dict(sim.profile(),phase="prelaunch")
        with self.assertRaisesRegex(Stop,"retired"):
            Session.new(self.root,profile,None,LIMITS,"ChatGPT")
        with self.assertRaisesRegex(Stop,"retired"):
            Session.new(self.root,profile,1,LIMITS,"ChatGPT",adaptive={})
        self.assertFalse((self.root/"private").exists())
        legacy=Session(self.root,"a"*12)
        legacy.folder.mkdir(parents=True)
        put(legacy.home/"current.json",dict(id=legacy.run))
        for config in ({},dict(strategy={},operate=True)):
            _seal(legacy.config,dict(setup=dict(id=legacy.run,mode="ChatGPT",profile=profile,adaptive=config)))
            with self.assertRaisesRegex(Stop,"retired"):
                legacy.advance(callback=sim.ask)
            for args in (["pending"],["reply","missing.json"],["report"],["drill","--current"],
                         ["--run",legacy.run,"send","J1","--sender","unused"]):
                with self.subTest(args=args), self.assertRaisesRegex(Stop,"retired"):
                    crew.main(args,self.root)
            self.assertEqual(list(legacy.folder.iterdir()),[legacy.config])

    def test_explicit_fixed_prelaunch_study_still_exports_a_public_request(self):
        brief=self.root/"mission.json"
        put(brief,dict(sim.profile(),phase="prelaunch"))
        with redirect_stdout(StringIO()):
            crew.main(["start","--fixed-study","--count","1","--mission",str(brief)],self.root)
        run=read(self.root/"private"/"teams"/"current.json")["id"]
        team=Session(self.root,run)
        self.assertNotIn("adaptive",team.current()["setup"])
        request,=(team.folder/"requests").glob("*.json")
        self.assertEqual(read(request)["stage"],"research")

    def test_restart_and_role_isolation(self):
        private=self.root/"private"
        private.mkdir()
        (private/"ICARUS-CONTEXT.md").write_text("old-tactic-marker")
        (self.root/"README.md").write_text("other-marker")
        s=self.new()
        todo=s.advance()
        audit=[]
        for _ in range(10):
            if not todo:
                break
            batch=[]
            for path in todo:
                req=read(path)
                audit.append(req["stage"])
                payload=req["payload"]
                self.assertNotIn("old-tactic-marker",encode(req))
                self.assertNotIn("other-marker",encode(req))
                if req["stage"]=="research":
                    self.assertEqual(set(payload),{"assignment","as_of"})
                    self.assertNotIn(sim.profile()["decision_context"],encode(req))
                if req["stage"]=="trial":
                    self.assertEqual(set(payload),{"role","tasks","instruction"})
                    self.assertNotIn("checks",encode(req))
                    self.assertNotIn("catalog",encode(req))
                if req["stage"]=="judge":
                    for sub in payload["submissions"]:
                        self.assertEqual(set(sub),{"label","answers"})
                    self.assertNotIn("instruction",payload)
                if req["stage"] in ("produce","review"):
                    self.assertEqual(len(payload["evidence"]),1)
                    self.assertNotIn("grades",encode(req))
                    self.assertIn("deliverable",payload["role"])
                    if req["stage"]=="review":
                        self.assertNotIn("instruction",payload)
                batch.append(self.response(path))
            s=Session(self.root,s.run)
            todo=s.advance(batch)
        self.assertEqual(audit.count("trial"),4)
        self.assertEqual(audit.count("judge"),2)
        self.assertEqual(audit.count("produce"),2)
        self.assertEqual(audit.count("review"),2)
        self.assertEqual([j["status"] for j in s.read()["jobs"]],["Prepared"]*2)
        self.assertTrue(s.report().is_file())
        self.assertEqual(self.new().current()["veterans"],[])
        with self.assertRaises(Stop):
            s.advance(batch)

    def test_prelaunch_rehearsal_does_not_enter_real_results(self):
        profile=dict(sim.profile(),phase="prelaunch")
        session=self.new(1,"API",profile=profile)
        def run(stage,instructions,payload,schema):
            if stage=="research":
                self.assertNotIn("phase",payload)
                self.assertNotIn(profile["decision_context"],encode(payload))
            if stage=="plan":
                self.assertIn("before launch", instructions)
            if stage=="produce":
                self.assertIn("failure responses", instructions)
                sample=sim.ask(stage,instructions,payload,schema)
                return dict(sample,
                    accepted=dict(response="Receipt A1",next_action="Check A1 before any retry."),
                    blocked=dict(response="Access denied",next_action="Pause and release the time."))
            if stage=="review":
                self.assertIn("draft alone cannot pass", instructions)
            return sim.ask(stage,instructions,payload,schema)
        session.advance(callback=run)
        self.assertEqual(session.read()["jobs"][0]["status"],"Rehearsed")
        page=session.report().read_text()
        for text in ("Prelaunch rehearsal", "Receipt A1", "Pause and release the time."):
            self.assertIn(text,page)
        self.assertTrue((session.folder/"J1.txt").exists())
        packet=dict(rows=[],as_of="2026-01-06T00:00:00Z",min_hours=24,max_hours=168,
                    require_continue=False,cost=0,placement="fake",placed_at="2026-01-02T00:00:00Z")
        self.assertTrue(session.measure("J1",packet)["preview"])
        with self.assertRaisesRegex(Stop, "Rehearsals"):
            session.measure("J1",packet,record=True)
        self.assertEqual(self.new(profile=profile).current()["setup"]["experience"],[])

    def test_prelaunch_rejects_draft_or_identical_reactions_before_review(self):
        for draft_only in (True,False):
            def incomplete(stage,instructions,payload,schema):
                self.assertNotEqual(stage,"review")
                response=sim.ask(stage,instructions,payload,schema)
                if stage=="produce" and not draft_only:
                    response.update(accepted=dict(response="OK",next_action="Submit again."),
                                    blocked=dict(response="Denied",next_action="submit again. "))
                return response
            session=self.new(1,"API",profile=dict(sim.profile(),phase="prelaunch"))
            with self.assertRaises(Stop):
                session.advance(callback=incomplete)
            self.assertFalse(session.record.exists())

    def test_unknown_phase_cannot_enable_operations(self):
        with self.assertRaises(Stop):
            self.new(profile=dict(sim.profile(),phase="prelauch"))

    def test_invalid_batch_cannot_poison_session(self):
        s=self.new()
        paths=s.advance()
        reply=self.response(paths[0])
        invalid=read(reply)
        invalid["urls"]=[]
        put(reply,invalid)
        with self.assertRaises(Stop):
            s.advance([reply])
        paths=s.advance([self.response(paths[0])])
        reply=self.response(paths[0])
        invalid=read(reply)
        invalid["output"]["jobs"]=[]
        put(reply,invalid)
        with self.assertRaises(Stop):
            s.advance([reply])
        self.assertEqual(len(_load(s.folder/"responses.json")),1)
        with self.assertRaises(Stop):
            s.advance([self.response(paths[0])]*2)
        self.assertTrue(s.advance([self.response(paths[0])]))

    def test_parallel_limits_repair_and_hold(self):
        s=self.new(5,"Simulation",dict(cash=8,minutes=22))
        def revise(stage,instructions,payload,schema):
            if stage=="review":
                return dict(verdict="revise",reason="Missing permission.")
            return sim.ask(stage,instructions,payload,schema)
        s.advance(callback=revise)
        j=s.read()["jobs"]
        self.assertEqual([x["status"] for x in j],["Held"]+["Deferred"]*4)
        self.assertEqual(j[0]["repairs"],1)
        self.assertTrue(s.report().exists())
        self.assertFalse((s.folder/"J1.txt").exists())

    def test_simulations_are_separate_and_produce_files(self):
        with redirect_stdout(StringIO()):
            crew.main(["demo"],root=self.root)
        a=next((self.root/"runs/teams").glob("*/team.json"))
        self.assertFalse((self.root/"private").exists())
        jobs=_load(a)["jobs"]
        self.assertEqual(len(jobs),5)
        self.assertEqual(len(list(a.parent.glob("J*.txt"))),4)
        self.assertEqual([x["audition"]["winner"] for x in jobs].count("generalist"),1)
        self.assertEqual(self.new().current()["setup"]["experience"],[])
        self.assertEqual(assess(dict(exposures=1,starts=1,returned=1,cost=2),1)["decision"],"Pause")

    def test_measured_method_can_compete_for_same_assignment_only(self):
        s=self.new(1,"API")
        s.advance(callback=sim.ask)
        rows=[dict(job=s.run+"-J1",visitor="v1",session=ss,event=ev,at=at)
              for ss,ev,at in [("s1","visit","2026-01-02T01:00:00Z"),
                               ("s1","start","2026-01-02T01:01:00Z"),
                               ("s2","return","2026-01-04T04:00:00Z")]]
        packet=dict(rows=rows*2,as_of="2026-01-10T01:01:00Z",min_hours=24,max_hours=168,
                    require_continue=False,cost=0,placement="observed-001",placed_at="2026-01-01T01:00:00Z")
        with self.assertRaises(Stop):
            s.measure("J1",dict(packet,as_of="2026-01-05T01:01:00Z"),record=True)
        before=s.record.read_bytes()
        self.assertEqual(s.measure("J1",packet)["summary"]["returned"],1)
        self.assertEqual(before,s.record.read_bytes())
        s.measure("J1",packet,record=True)
        self.assertNotIn("observed-001",s.record.read_text())
        self.assertEqual(s.read()["jobs"][0]["status"],"Measured")
        with self.assertRaises(Stop):
            s.measure("J1",packet,record=True)
        other=self.new(profile=dict(sim.profile(),decision_context="Different mandate."))
        self.assertEqual(other.current()["setup"]["experience"],[])
        cfg=self.new().current()
        self.assertEqual(len(cfg["setup"]["experience"]),1)
        plan=deepcopy(sim.ask("plan","",dict(count=1),None)["jobs"][0])
        plan["method"]="Try an alternative."
        self.assertEqual(len(assemble(cfg["setup"],plan,cfg["veterans"])),3)
        plan["role"]["deliverable"]="A completely different deliverable."
        self.assertEqual(len(assemble(cfg["setup"],plan,cfg["veterans"])),2)
