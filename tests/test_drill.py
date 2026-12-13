"""Exercise execution, failure, budget, learning and mission boundaries without I/O to services."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from icarus import drill, simulation
from icarus.evidence import Stop, encode
from icarus.runner import put
from icarus.session import Session
from icarus.workforce import planning, question


class Drill(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.file = self.root / "private" / "mission.json"
        self.file.parent.mkdir()
        self.profile = dict(simulation.profile(),phase="prelaunch")
        put(self.file,self.profile)
        network = patch("socket.socket.connect",side_effect=AssertionError("Offline only"))
        network.start()
        self.addCleanup(network.stop)

    def new(self, phase="prelaunch", count=5):
        return Session.new(self.root,dict(self.profile,phase=phase),count,dict(cash=20,minutes=47),
                           "API",mission=self.file if phase=="prelaunch" else None)

    def team(self):
        s=self.new()
        s.advance(callback=simulation.rehearsal)
        return s

    def test_reassign_only_on_confirmed_release(self):
        s=self.team()
        data=s.read()
        cases=drill.stress_test(data,with_billing=True)
        normal=drill.exercise(data,cases)
        self.assertEqual(normal["spent"],dict(cash=12,minutes=47))
        self.assertEqual(normal["remaining"],dict(cash=8,minutes=0))
        self.assertEqual([j["decision"] for j in normal["jobs"]][1:3],["Rework","Retest"])
        self.assertEqual(normal["jobs"][2]["counts"]["retained"],1)
        self.assertEqual(normal["jobs"][1]["counts"]["retained"],0)
        self.assertEqual([e["job"] for e in normal["events"] if e["action"]=="reassign"],["J3"])
        self.assertEqual(normal["waiting"],["J4"])
        cases["J1"]["status"]="unknown"
        frozen=drill.exercise(data,cases)
        self.assertEqual(frozen["reserved"],dict(cash=8,minutes=20))
        self.assertEqual(frozen["waiting"],["J3","J4"])
        self.assertFalse(any(j.get("counts") for j in frozen["jobs"][2:]))
        cases["J1"]=dict(status="accepted",actual=dict(cash=8,minutes=20))
        success=drill.exercise(data,cases)
        self.assertEqual(success["waiting"],["J3","J4"])
        self.assertEqual(success["spent"],dict(cash=20,minutes=40))

    def test_restart_is_idempotent_and_synthetic_feedback_never_enters_live_plan(self):
        s=self.team()
        with patch("icarus.drill.allocate",wraps=drill.allocate) as invoke:
            with ThreadPoolExecutor(max_workers=3) as pool:
                out=list(pool.map(lambda _:drill.run(Session(self.root,s.run)),range(3)))
            self.assertEqual(invoke.call_count,1)
        self.assertEqual(out[0],out[-1])
        self.assertTrue(out[0][0].exists())
        self.assertNotIn("sim0", (s.folder/"drill.json").read_text())
        self.assertFalse((s.folder/"../.."/"dispatch.json").exists())
        cases=drill.stress_test(s.read())
        cases["J1"]["status"]="unknown"
        with self.assertRaises(Stop):
            drill.run(s,cases)
        new=self.new().current()["setup"]
        self.assertEqual(new["experience"],[])
        payload=planning(new,{})["payload"]
        self.assertEqual(payload["rehearsal"]["activated"],["J3"])
        self.assertTrue(payload["rehearsal"]["worker_lessons"])
        self.assertNotIn("retained",payload["rehearsal"]["decisions"][2])
        self.assertNotIn(s.run,encode(question(self.profile,new["created"])))
        live=self.new("operating").current()["setup"]
        self.assertNotIn("rehearsal",planning(live,{})["payload"])
        self.assertNotIn(s.run,encode(live))
        changed=dict(self.profile,decision_context="Another objective.")
        other=Session.new(self.root,changed,1,dict(cash=0,minutes=0),"ChatGPT")
        self.assertFalse(other.current()["setup"]["practice"])

    def test_an_unchanged_plan_after_a_block_actually_runs_a_different_worker_first(self):
        first=self.team()
        _,report=drill.run(first)
        self.assertEqual(report["events"][0]["job"],"J1")
        second=self.team()
        _,repeat=drill.run(second)
        self.assertEqual([e["job"] for e in repeat["events"] if e["action"]=="reserve"],["J2","J3"])
        self.assertIn("J1",repeat["waiting"])
        self.assertFalse(second.current()["setup"]["experience"])
        self.assertNotIn("blocked_operations",planning(second.current()["setup"],{})["payload"]["rehearsal"])

    def test_bad_standby_cost_and_same_action_under_an_alias(self):
        team=self.team()
        cases=drill.stress_test(team.read())
        cases["J4"]["actual"]["cash"]=-1
        with self.assertRaises(Stop):
            drill.run(team,cases)
        self.assertFalse((team.folder/"drill.json").exists())
        data=team.read()
        first,other=data["jobs"][:2]
        other["output"]["asset"]="  "+first["output"]["asset"].upper()
        other["access"]=first["access"]
        with self.assertRaisesRegex(Stop,"Repeated action"):
            drill.exercise(data,drill.stress_test(data))

    def test_changed_brief_stops_before_provider_and_before_rehearsal(self):
        s=self.team()
        pending=self.new()
        put(self.file,dict(self.profile,phase="operating"))
        with self.assertRaisesRegex(Stop,"mandate changed"):
            pending.advance(callback=lambda **kw:self.fail("Stale job reached provider"))
        with self.assertRaisesRegex(Stop,"mandate changed"):
            drill.run(s)
        self.assertFalse((s.folder/"drill.json").exists())

    def test_brief_change_during_provider_stops_other_stages(self):
        session=self.new(count=1)
        def change(**kwargs):
            self.assertEqual(kwargs["stage"],"research")
            put(self.file,dict(self.profile,public_question="New assignment"))
            return simulation.rehearsal(**kwargs)
        with self.assertRaisesRegex(Stop,"mandate changed"):
            session.advance(callback=change)
        self.assertFalse(session.record.exists())

    def test_reject_wrong_receipts_or_mixed_cohorts(self):
        session=self.team()
        cases=drill.stress_test(session.read(),with_billing=True)
        cases["J2"]["cohort"]["rows"][0]["job"]="other"
        with self.assertRaises(Stop):
            drill.run(session,cases)
        cases=drill.stress_test(session.read(),with_billing=True)
        cases["J1"]["cohort"]=cases["J2"]["cohort"]
        with self.assertRaises(Stop):
            drill.run(session,cases)
        self.assertFalse((session.folder/"drill.json").exists())
        operating=self.new("operating")
        operating.advance(callback=simulation.ask)
        with self.assertRaises(Stop):
            drill.run(operating)

    def test_offline_build_check_uses_no_private_team(self):
        marker=self.file.read_bytes()
        path,report=drill.offline(self.root)
        self.assertIn("runs",path.parts)
        self.assertEqual(marker,self.file.read_bytes())
        self.assertFalse((self.file.parent/"teams").exists())
        self.assertEqual(report["jobs"][4]["status"],"held")
