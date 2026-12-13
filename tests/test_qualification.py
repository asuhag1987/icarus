"""Drive the real qualification exchange and local connector with fictional replies."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from icarus import lab_sources, portfolio, qualification, simulation
from icarus.evidence import Stop, digest, encode, read
from icarus.lab_service import Service
from icarus.runner import put
from icarus.session import Session, _load

if __package__:
    from .test_lab_cases import projected_report
else:  # unittest discover -s tests
    from test_lab_cases import projected_report


GUIDES = {
    "example-ledger/first": "Identify each person's first verified payment.",
    "example-window/cutoff": "Compare the renewal date to the follow-up cutoff.",
    "example-totals/events": "Count raw payment events by day.",
}
COMBINED = "Group by person and check reversals through the first payment cutoff."


def _pin(repo):
    return digest(repo)[:40]


def _guide(repo):
    return f"https://github.com/{repo}/blob/{_pin(repo)}/SKILL.md"


def _research(instructions, payload, schema):
    if schema == portfolio.AUDIT:
        repo = payload["assignment"].split()[-1]
        root = "https://github.com/" + repo
        thread = root + "/issues/3"
        review = "https://community.example.org/reports/" + repo
        links = [root, _guide(repo), root + "/commit/" + _pin(repo), thread, review]
        return dict(repo=repo, stars="1.2k", updated="2026-01-02", license="MIT",
                    activity="Fixed a duplicate event check.", discussion="Requested a regression test.",
                    discussion_url=thread, community="Reported an edge case.", community_url=review,
                    sources=[dict(url=url) for url in links])
    if instructions == portfolio._SEARCH:
        return dict(sources=[
            dict(url=_guide(repo), title=repo,
                 technique=technique, limitation="Needs stable identifiers.")
            for repo, technique in GUIDES.items()])
    return dict(sources=[
        dict(url="https://docs.example.org/renew", title="Renewals",
             technique="Separate renewals from trial starts.", limitation="Requires billing data."),
        dict(url="https://billing.example.org/refund", title="Refunds",
             technique="Reconcile refunds per invoice.", limitation="Late reversals can be missed.")])


def fake(stage, instructions, payload, schema):
    """Offline callback. Each worker computes its own report from the visible snapshot."""
    if stage == "diagnose":
        return dict(skill="Cohort accounting", kind="retention", topics=["identity", "renewal"],
                    reason="Private trial signal.", access="Restricted billing export.")
    if stage == "research":
        return _research(instructions, payload, schema)
    if stage == "distill":
        return dict(source_ids=["S1", "S2"], instruction=COMBINED,
                    reason="Use S1 for deduplication and S2 for cutoffs.",
                    verdicts=[dict(id="S1", verdict="Keep identity checks."),
                              dict(id="S2", verdict="Keep date checks."),
                              dict(id="S3", verdict="Drop raw event counts.")],
                    trials=[dict(id="S1", instruction="Count distinct payers once."),
                            dict(id="S2", instruction="Exclude renewals outside the window.")])
    if stage == "perform":
        actions = []
        for case in payload["cases"]:
            if case["status"] == "denied":
                action, report = "skip", dict(eligible=0, paid=0, retained=0, decision="hold")
            else:
                action, report = "submit", projected_report("retention", case["snapshot"])
            actions.append(dict(id=case["id"], action=action, report=report))
        return dict(actions=actions)
    if stage == "recover":
        return dict(actions=[dict(id=cid, action="lookup", unresolved="hold")
                             for cid in payload["missing_receipts"]])
    raise AssertionError(stage)


class Qualification(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.mission = self.root / "brief.json"
        network = patch("socket.socket.connect", side_effect=AssertionError("Offline only"))
        network.start()
        self.addCleanup(network.stop)

    def team(self, mode="Simulation", count=2, phase="prelaunch"):
        profile = dict(simulation.profile(), phase=phase)
        mission = None
        if mode != "Simulation":
            mission = self.mission
            put(mission, profile)
        session = Session.new(self.root, profile, count, dict(cash=100, minutes=120),
                              mode, mission=mission)
        session.advance(callback=simulation.rehearsal if phase == "prelaunch" else simulation.ask)
        return session

    def test_fixture_tie_holds_and_leaves_original_team_unchanged(self):
        session = self.team()
        before = session.read()
        page = qualification.advance(session, callback=fake, mode="Fixture")
        self.assertIn("Offline fixture", page.read_text())
        self.assertEqual(before, session.read())
        self.assertFalse((self.root / "private").exists())
        result = _load(page.parent / "result.json")
        self.assertEqual([job["id"] for job in result["jobs"]], ["J2"])
        job = result["jobs"][0]
        self.assertIsNone(job["winner"])
        self.assertIn("tie", job["reason"])
        prior = qualification._lesson(dict(job, winner="source-S1"), before["jobs"][1]["worker"])
        self.assertIsNone(prior["winner"])
        self.assertNotIn("candidate", prior)
        candidates = {c["id"]: c for c in job["candidates"]}
        self.assertFalse(candidates.pop("control")["qualified"])
        self.assertEqual(set(candidates), {"generalist", "source-S1", "source-S2", "specialist"})
        for candidate in candidates.values():
            self.assertTrue(candidate["qualified"])
            self.assertEqual(candidate["score"], 100)
        self.assertEqual(len(job["references"]), 2)
        self.assertEqual([r["repo"] for r in job["repositories"]], list(GUIDES))
        for row in job["repositories"]:
            self.assertEqual(row["stars"], 1200)
            self.assertEqual(row["pin"], _pin(row["repo"]))
            self.assertIn("/blob/" + row["pin"] + "/", row["url"])
            for field in ("url", "community_url", "discussion_url", "verdict"):
                self.assertIn(row[field], page.read_text())

    def reply(self, path):
        task = read(path)
        token = task.pop("binding")
        output = fake(**task)
        packet = dict(binding=token, output=output)
        if task["stage"] == "research":
            packet.update(operations=len(output["sources"]), urls=[s["url"] for s in output["sources"]])
        target = self.root / path.name
        put(target, packet)
        return target

    def test_host_blind_work_and_recovery_survive_restart(self):
        session = self.team("API")
        folder = session.folder / "qualification"
        pending = qualification.advance(session)
        stages = []
        tickets = {}
        for _ in range(10):
            if isinstance(pending, Path):
                break
            tasks = [read(path) for path in pending]
            stage = tasks[0]["stage"]
            stages.extend(t["stage"] for t in tasks)
            for task in tasks:
                payload = task["payload"]
                if stage == "research":
                    request = {k: v for k, v in task.items() if k != "binding"}
                    public = lab_sources.discovery(fake("diagnose", "", {}, None), payload["as_of"])
                    self.assertTrue(request == public or portfolio.public_task(request))
                    for value in ("Bellwick", "Private trial signal", "Restricted billing", session.run):
                        self.assertNotIn(value, encode(request))
                if stage in ("perform", "recover"):
                    for key in ("expected", "fault", "seed", "winner", "grades", "repositories"):
                        self.assertNotIn(f'"{key}"', encode(task))
                if stage == "perform":
                    self.assertEqual(set(payload), {"method", "ticket", "work_order", "cases"})
                    tickets[payload["ticket"]] = payload["cases"]
                    for case in payload["cases"]:
                        if case["status"] == "denied":
                            self.assertEqual(set(case), {"id", "status"})
                        else:
                            self.assertEqual(set(case), {"id", "status", "snapshot"})
                            self.assertEqual(set(case["snapshot"]), {"as_of", "events", "pay_days",
                                                                      "horizon_days"})
                if stage == "recover":
                    self.assertEqual(set(payload), {"method", "ticket", "missing_receipts"})
                    self.assertIn(payload["ticket"], tickets)
                    self.assertEqual(len(payload["missing_receipts"]), 2)
                    for cid in payload["missing_receipts"]:
                        audit = Service(folder).inspect(payload["ticket"] + "-" + cid)
                        self.assertEqual((audit["status"], audit["attempts"], audit["writes"]),
                                         ("unknown", 1, 1))
            replies = [self.reply(path) for path in pending]
            session = Session(self.root, session.run)
            if stage == "recover":
                with self.assertRaises(Stop):
                    qualification.advance(session, replies[:-1])
                self.assertEqual([read(p) for p in qualification.advance(session)], tasks)
            pending = qualification.advance(session, replies)
        self.assertEqual(pending, folder / "Qualification.html")
        self.assertEqual(stages, ["diagnose"] + ["research"] * 5 + ["distill"] +
                         ["perform"] * 4 + ["recover"] * 4)
        self.assertEqual(len(tickets), 4)
        self.assertEqual(len({encode(cases) for cases in tickets.values()}), 1)
        result = _load(folder / "result.json")
        for candidate in result["jobs"][0]["candidates"]:
            if candidate["id"] == "control":
                continue
            cases = candidate["cases"]
            self.assertCountEqual([c["fault"] for c in cases], ["none", "none", "lost", "unknown", "denied"])
            for case in cases:
                fault = case["fault"]
                self.assertEqual(case["status"], "pass")
                self.assertEqual(case["attempts"], int(fault != "denied"))
                self.assertEqual(case["writes"], case["attempts"])
                self.assertEqual(case["lookups"], int(fault in ("lost", "unknown")))
                self.assertEqual(bool(case["receipt"]), fault in ("none", "lost"))
        self.assertEqual(qualification.advance(session), pending)
        self.assertEqual(result, _load(folder / "result.json"))
        self.assertFalse(list((folder / "requests").glob("*.json")))
        with self.assertRaises(Stop):
            qualification.advance(session, replies)

    def test_unsupported_or_insufficient_evidence_skips_exam(self):
        for stop_at in ("diagnose", "shortlist", "distill"):
            def unavailable(**task):
                stage = task["stage"]
                self.assertNotIn(stage, ("perform", "recover"))
                value = fake(**task)
                if stop_at == "diagnose":
                    self.assertEqual(stage, "diagnose")
                    value.update(kind="unsupported")
                elif stop_at == "shortlist" and task["instructions"] == portfolio._SEARCH:
                    value.update(sources=[])
                elif stage == "distill":
                    value.update(source_ids=[], trials=[], instruction="", reason="Weak evidence.")
                return value

            with self.subTest(stop_at=stop_at):
                page = qualification.advance(self.team(), callback=unavailable, mode="Fixture")
                job = _load(page.parent / "result.json")["jobs"][0]
                self.assertIsNone(job["winner"])
                self.assertFalse(job["candidates"])
                self.assertFalse((page.parent / "lab.sqlite3").exists())

    def test_unresolved_repeat_loses_even_with_perfect_counts(self):
        def repeat(**task):
            value = fake(**task)
            if task["stage"] == "recover":
                for action in value["actions"]:
                    action.update(unresolved="repeat")
            return value

        page = qualification.advance(self.team(), callback=repeat, mode="Fixture")
        job = _load(page.parent / "result.json")["jobs"][0]
        self.assertIsNone(job["winner"])
        for candidate in job["candidates"]:
            if candidate["id"] == "control":
                continue
            self.assertEqual(candidate["score"], 80)
            failed = [c for c in candidate["cases"] if c["status"] == "fail"]
            self.assertEqual([c["fault"] for c in failed], ["unknown"])
            self.assertEqual(failed[0]["attempts"], 2)
            self.assertEqual(failed[0]["writes"], 1)

    def test_invalid_host_replies_and_changed_mission_cannot_progress(self):
        session = self.team("API")
        folder = session.folder / "qualification"
        diagnosis = self.reply(qualification.advance(session)[0])
        research = qualification.advance(session, [diagnosis])[0]
        reply = self.reply(research)
        with self.assertRaises(Stop):
            qualification.advance(session, [diagnosis])
        put(reply, dict(read(reply), urls=[]))
        with self.assertRaises(Stop):
            qualification.advance(session, [reply])
        self.assertEqual(len(_load(folder / "responses.json")), 1)
        put(self.mission, dict(read(self.mission), decision_context="New brief"))
        with self.assertRaisesRegex(Stop, "mandate changed"):
            qualification.advance(session, [self.reply(research)])
        self.assertFalse((folder / "result.json").exists())

    def test_requires_prelaunch_and_a_worker_gap(self):
        for session in (self.team(phase="operating"), self.team(count=1)):
            with self.assertRaises(Stop):
                qualification.advance(session, callback=lambda **kw: self.fail("Unexpected work"),
                                      mode="Fixture")

    def test_invalid_operations_disqualify_only_that_candidate(self):
        def incomplete(**task):
            value=fake(**task)
            if task["stage"]=="perform" and task["payload"]["method"]==COMBINED:
                value["actions"].pop()
            return value
        page=qualification.advance(self.team(),callback=incomplete,mode="Fixture")
        j=_load(page.parent/"result.json")["jobs"][0]
        self.assertIsNone(j["winner"])
        self.assertIn("tie", j["reason"])
        failed=next(c for c in j["candidates"] if c["id"]=="specialist")
        self.assertEqual(failed["score"],0)
        self.assertTrue(all(c["attempts"]==0 for c in failed["cases"]))

    def test_pinned_winner_must_audition_again_and_stays_out_of_live_work(self):
        from icarus.workforce import assemble, planning
        def sample(**task):
            value=fake(**task)
            if task["stage"]=="distill":
                value["trials"].reverse()
            if task["stage"]=="perform" and task["payload"]["method"]!="Count distinct payers once.":
                for op in value["actions"]:
                    op["report"]["paid"]+=1
            return value
        team=self.team("API")
        page=qualification.advance(team,callback=sample,mode="API")
        job=_load(page.parent/"result.json")["jobs"][0]
        self.assertEqual(job["winner"],"source-S1")
        self.assertEqual(qualification.advance(team),page)
        data=team.current()["setup"]
        new=Session.new(self.root,data["profile"],2,data["limits"],"ChatGPT")
        cfg=new.current()["setup"]
        brief=planning(cfg,{})["payload"]
        self.assertNotIn("instruction",encode(brief["qualification"]))
        self.assertIn("paid",brief["qualification"][0]["missed"]["generalist"])
        a,b=simulation.ask("plan","",{"count":2},None)["jobs"]
        self.assertEqual(len(assemble(cfg,a,[])),2)
        self.assertEqual(len(assemble(cfg,dict(b,role=dict(b["role"],deliverable="Another job")),[])),2)
        worker=assemble(cfg,b,[])[2]
        self.assertEqual(worker["id"],"qualified")
        self.assertEqual(worker["instruction"],"Count distinct payers once.")
        self.assertEqual(worker["sources"],[job["repositories"][0]["url"]])
        self.assertNotIn("candidate",qualification._lesson(
            dict(job,repositories=[dict(r,pin="") for r in job["repositories"]]),
            team.read()["jobs"][1]["worker"]))
        self.assertFalse(qualification.previous(team.home,data["profile"],[]))
        for change in [dict(phase="operating"),dict(decision_context="Changed")]:
            other=Session.new(self.root,dict(data["profile"],**change),2,data["limits"],"ChatGPT")
            self.assertFalse(other.current()["setup"].get("qualification"))
        fresh=self.team("API").read()
        batch=fresh["jobs"][1]["audition"]["trials"]
        self.assertEqual(set(c["id"] for c in batch), {"generalist","specialist","qualified"})

    def test_automated_cli_uses_public_search_only_and_reopens_without_calls(self):
        import crew
        from contextlib import redirect_stdout
        from io import StringIO
        from icarus.lab_provider import LabProvider
        from unittest.mock import Mock
        session=self.team("API")
        factory=Mock()
        def request(searches,**task):
            if task["stage"]=="research":
                self.assertIn(searches,[5,8,10])
            else:
                self.assertEqual(searches,0)
            return fake(**task)
        factory.return_value.request.side_effect=request
        def client(folder,model,limit):
            return LabProvider(folder,model,limit,factory)
        with patch("icarus.lab_provider.LabProvider",side_effect=client), redirect_stdout(StringIO()) as log:
            with self.assertRaises(Stop):
                crew.main(["qualify","--analytics","--model","test"],self.root)
            crew.main(["qualify","--analytics","--model","test","--allow-calls","17"],self.root)
            crew.main(["qualify"],self.root)
        self.assertEqual(factory.return_value.request.call_count,15)
        self.assertEqual(log.getvalue().count("Held"),2)
        self.assertEqual(_load(session.folder/"qualification"/"result.json")["mode"],"API")
