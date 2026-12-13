"""Fictional replies must remain deterministic and exercise the actual selection gates."""
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from icarus.abilities import catalog
from icarus.audition import audition
from icarus.evidence import Stop
from icarus.model import RESEARCH_SCHEMA, validate
from icarus.simulation import ask, profile, results
from icarus.workforce import ASSET, BASE, PLAN, REVIEW, evidence, specification, work


class Simulation(TestCase):
    def setUp(self):
        network = patch("socket.socket.connect", side_effect=AssertionError("offline only"))
        network.start()
        self.addCleanup(network.stop)
        self.goal = profile()
        with TemporaryDirectory() as directory:
            self.methods = {m["id"] for m in catalog(directory)}
        self.plan = ask("plan", "", {"count": 5}, PLAN)
        self.jobs = self.plan["jobs"]

    def test_synthetic_sources_match_roles_and_fit_one_budget(self):
        sources = ask("research", "", self.goal, RESEARCH_SCHEMA)
        validate(sources, RESEARCH_SCHEMA)
        validate(self.plan, PLAN)
        self.assertIn("Fictional", self.goal["decision_context"])
        self.assertTrue(all(s["url"].startswith("https://walks.example.org/") for s in sources["sources"]))
        self.assertEqual(len(set(j["title"] for j in self.jobs)), 5)
        self.assertLessEqual(sum(j["cash"] for j in self.jobs), 100)
        self.assertLessEqual(sum(j["minutes"] for j in self.jobs), 120)
        for i, job in enumerate(self.jobs):
            self.assertEqual(job["source_ids"], [f"S{i+1}"])
            self.assertTrue(set(job["skills"]) <= self.methods)
            self.assertEqual(ask("plan", "", {"count": i+1}, PLAN)["jobs"], self.jobs[:i+1])

    def test_real_selection_rules_cover_baseline_specialist_and_hold(self):
        winners = set()
        for job in self.jobs:
            candidates = [dict(id="generalist", instruction=BASE),
                          dict(id="specialist", instruction=job["method"])]
            for seed in (1, 2):
                trial = audition(job["role"], job["cases"], candidates, ask, seed=seed)
                if seed == 1:
                    first = trial["winner"]
                    winners.add(first)
                else:
                    self.assertEqual(trial["winner"], first)
        self.assertEqual(winners, {None, "specialist", "generalist"})

    def test_workforce_holds_exact_tie_and_replays_historical_choice(self):
        setup = specification("fixture", 1, self.goal, dict(cash=100, minutes=120),
                              [], "2026-01-01", "Simulation")
        facts = evidence(ask("research", "", self.goal, RESEARCH_SCHEMA))
        calls = []

        def tied(stage, instructions, payload, schema):
            calls.append(stage)
            reply = ask(stage, instructions, payload, schema)
            if stage == "judge":
                for grade in reply["grades"]:
                    grade["score"] = 90
            return reply

        job = work(setup, 0, self.jobs[0], facts, tied, [], "")
        self.assertEqual(job["status"], "Held")
        self.assertIsNone(job["audition"]["winner"])
        self.assertNotIn("produce", calls)
        del setup["audition_rule"]
        old = work(setup, 0, self.jobs[0], facts, tied, [], "")
        self.assertEqual(old["audition"]["winner"], "generalist")
        self.assertEqual(old["status"], "Prepared")

    def test_output_review_and_simulated_results(self):
        for i, job in enumerate(self.jobs):
            asset = ask("produce", "", {"job": job}, ASSET)
            validate(asset, ASSET)
            if i == 0:
                self.assertTrue(all(len(line) <= 90 for line in asset["asset"].splitlines()))
            check = ask("review", "", {"job": job, "output": asset}, REVIEW)
            validate(check, REVIEW)
            self.assertEqual(check["verdict"], "pass")
            asset["asset"] = "unexpected new copy"
            self.assertEqual(ask("review", "", {"job": job, "output": asset}, REVIEW)["verdict"], "revise")
            observed = results(job, i)
            self.assertEqual(observed, results(job, 4-i))
            self.assertTrue(0 <= observed["cost"] <= job["cash"])
            self.assertTrue(0 <= observed["returned"] <= observed["starts"] <= observed["exposures"])
        with self.assertRaises(Stop):
            ask("send", "", {}, {})
        with self.assertRaises(Stop):
            results(dict(title="Real campaign"), 0)
