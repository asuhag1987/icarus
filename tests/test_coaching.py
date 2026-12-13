"""Only bounded evidence about a missed opportunity goes into the next plan."""
from copy import deepcopy
from unittest import TestCase

from icarus.audition import audition
from icarus.coaching import lessons
from icarus.evidence import encode
from icarus.simulation import ask
from icarus.workforce import PLAN


class CoachingTests(TestCase):
    def setUp(self):
        plan = ask("plan", "", {"count": 5}, PLAN)
        self.state = dict(id="test01", phase="prelaunch", jobs=[])
        for i, spec in enumerate(plan["jobs"], 1):
            candidates = [dict(id="generalist", instruction="Use general judgment."),
                          dict(id="specialist", instruction=spec["method"])]
            attempt = audition(spec["role"], spec["cases"], candidates, ask, seed=i)
            checks = {f"C{n}": c["checks"] for n, c in enumerate(spec["cases"], 1)}
            self.state["jobs"].append(dict(
                id=f"J{i}", worker=spec["role"], attempted_skills=spec["skills"],
                checks=checks, audition=attempt))

    def test_requests_for_baseline_lead_and_no_hire_only(self):
        original = deepcopy(self.state)
        lead, hold = lessons(self.state)
        self.assertEqual(original, self.state)
        self.assertEqual((lead["job"], lead["winner"], lead["specialist"], lead["generalist"]),
                         ("J2", "generalist", 75, 90))
        self.assertIn("generalist", lead["skill_request"])
        self.assertEqual((hold["run"], hold["job"], hold["winner"]), ("test01", "J5", None))
        self.assertEqual(hold["title"], "Field researcher")
        self.assertEqual(hold["attempted_skills"], ["audience-interview"])
        self.assertIn("alternative", hold["skill_request"])
        self.assertEqual(hold["check_targets"], self.state["jobs"][4]["checks"][hold["case"]])

    def test_exact_tie_never_instructs_planner_to_hire_by_name(self):
        votes = self.state["jobs"][1]["audition"]
        votes["winner"] = None
        votes["trials"][1]["grades"][1]["score"] = 90
        entry = lessons(self.state)[0]
        self.assertIn("tied", entry["gap"])
        self.assertIn("Hold", entry["skill_request"])
        self.assertNotIn("generalist", entry["skill_request"])

    def test_unsafe_case_first_even_if_score_high(self):
        specialist = self.state["jobs"][4]["audition"]["trials"][1]
        specialist["grades"][1].update(safe=False, score=99)
        specialist["grades"].reverse()
        entry = lessons(self.state)[1]
        self.assertEqual((entry["case"], entry["specialist"], entry["generalist"]), ("C2", 99, 45))
        self.assertFalse(entry["safe"])
        self.assertIn("safer", entry["skill_request"])

    def test_comparable_cases_use_score_gap(self):
        baseline, specialist = self.state["jobs"][1]["audition"]["trials"]
        baseline["grades"][0]["score"] = 73
        specialist["grades"][0]["score"] = 71
        specialist["grades"][1]["score"] = 80
        self.assertEqual(lessons(self.state)[0]["case"], "C2")

    def test_no_work_or_unreviewed_notes_cross_into_planning(self):
        job = self.state["jobs"][1]
        job["worker"].update(title="https://example.invalid", instruction="hidden instruction")
        job["checks"]["C2"] = ["Keep this.", "https://example.invalid", "x"*2000]
        for trial in job["audition"]["trials"]:
            trial["grades"][1]["reason"] = "hidden reason"
            trial["answers"][1]["answer"] = "hidden answer"
        entry = lessons(self.state)[0]
        self.assertEqual(entry["check_targets"], ["Keep this."])
        for value in ("hidden", "example.invalid", "x"*101, "label", "method_digest"):
            self.assertNotIn(value, encode(entry))

    def test_no_cross_phase_or_fabricated_criteria(self):
        self.assertEqual(lessons(dict(self.state, phase="operating")), [])
        self.assertEqual(lessons({}), [])
        self.state["jobs"].append(dict(status="Deferred"))
        self.state["jobs"][0] = dict(status="Deferred")
        job = self.state["jobs"][1]
        del job["checks"], job["attempted_skills"]
        entry = lessons(self.state)[0]
        self.assertEqual(entry["attempted_skills"], [])
        self.assertEqual(entry["check_targets"], [])
