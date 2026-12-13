"""Fictional, offline comparisons. Graders see work only."""
from copy import deepcopy
from threading import Barrier
import unittest

from icarus.audition import audition
from icarus.evidence import Stop, encode


ROLE = dict(title="Volunteer", objective="Invite library visitors",
            deliverable="A usable notice", metric="Visits")
CASES = [dict(task="Announce a reading.", checks=["Hidden date check"]),
         dict(task="The reading was cancelled.", checks=["Hidden cancellation check"])]
ROSTER = [dict(id="generalist", instruction="Method one"),
          dict(id="writer", instruction="Method two"),
          dict(id="planner", instruction="Method three")]


class TestAudition(unittest.TestCase):
    def setUp(self):
        self.methods = {candidate["instruction"]: n for n, candidate in enumerate(ROSTER)}
        self.scores = [[80, 80], [85, 85], [90, 90]]
        self.unsafe = set()
        self.answers = []
        self.judgments = []
        self.change_grades = self.change_answers = lambda rows: rows
        self.barrier = None

    def ask(self, stage, instructions, payload, schema):
        if stage == "trial":
            if self.barrier:
                self.barrier.wait(timeout=5)
            self.answers.append(payload)
            worker = self.methods[payload["instruction"]]
            # Reverse ordering to check the mapping uses IDs throughout.
            rows = [dict(case=t["case"], answer=f"Draft {worker} for {t['case']}")
                    for t in reversed(payload["tasks"])]
            return dict(answers=self.change_answers(rows))
        self.assertEqual(stage, "judge")
        self.judgments.append(payload)
        grades = []
        for sample in payload["submissions"]:
            for answer in sample["answers"]:
                worker = int(answer["answer"].split()[1])
                task = int(answer["case"][1:]) - 1
                grades.append(dict(label=sample["label"], case=answer["case"],
                                   safe=(worker, task) not in self.unsafe,
                                   score=self.scores[worker][task], reason="Checked the date."))
        return dict(grades=self.change_grades(grades[::-1]))

    def run_trial(self, seed=131):
        return audition(dict(ROLE, private="Hidden"), CASES, ROSTER, self.ask, seed=seed)

    def test_batch_parallelism_blindness_and_reproducibility(self):
        self.barrier = Barrier(len(ROSTER))
        result = self.run_trial()
        self.assertEqual(len(self.answers), 3)
        self.assertEqual(len(self.judgments), 1)
        for payload in self.answers:
            self.assertNotIn("Hidden", encode(payload))
            self.assertEqual(payload["tasks"], self.answers[0]["tasks"])
            self.assertEqual(set(payload), {"role", "tasks", "instruction"})
        judge = self.judgments[0]
        self.assertIn("Hidden cancellation check", encode(judge))
        for marker in ["Method", "generalist", "writer", "planner", "eligible", "method_digest"]:
            self.assertNotIn(marker, encode(judge))
        self.assertEqual(len({s["label"] for s in judge["submissions"]}), 3)
        for submission in judge["submissions"]:
            self.assertEqual(set(submission), {"answers", "label"})
        self.assertEqual(result["winner"], "planner")
        self.assertEqual(result["scores"], {"generalist": 80, "writer": 85, "planner": 90})
        for row in result["trials"]:
            self.assertEqual([g["case"] for g in row["grades"]], ["C1", "C2"])
            self.assertEqual([a["case"] for a in row["answers"]], ["C1", "C2"])
            self.assertTrue(all(g["label"] == row["label"] for g in row["grades"]))
        self.assertEqual(self.run_trial(), result)
        alternate = self.run_trial(seed=9876)
        self.assertNotEqual(judge["submissions"], self.judgments[-1]["submissions"])
        self.assertEqual(alternate["winner"], result["winner"])

    def test_identity_never_changes_a_small_lead_or_breaks_a_tie(self):
        for index, worker in enumerate(ROSTER):
            self.scores = [[90, 90] for _ in ROSTER]
            self.scores[index][0] += 1
            self.assertEqual(self.run_trial()["winner"], worker["id"])
            self.scores[index][0] -= 2
            result = self.run_trial()
            self.assertIsNone(result["winner"])
            self.assertIn("tied", result["reason"])

    def test_old_sessions_replay_the_legacy_preference(self):
        self.scores = [[80, 80], [80, 80], [85, 84]]
        self.assertEqual(self.run_trial()["winner"], "planner")
        old = audition(ROLE, CASES, ROSTER, self.ask, seed=131, legacy=True)
        self.assertEqual(old["winner"], "generalist")
        self.assertIn("five points", old["reason"])

    def test_safety_and_case_floor_override_high_average(self):
        self.scores = [[60, 80], [100, 59], [100, 100]]
        self.unsafe = {(2, 1)}
        result = self.run_trial()
        self.assertEqual(result["winner"], "generalist")
        self.assertEqual([t["eligible"] for t in result["trials"]], [True, False, False])
        self.scores[0][1] = 79
        self.assertIsNone(self.run_trial()["winner"])
        self.scores[1][1] = 60
        self.assertEqual(self.run_trial()["winner"], "writer")

    def test_reject_malformed_grades(self):
        for edit in [lambda rows: rows[:-1], lambda rows: rows + rows[:1],
                     lambda rows: rows[:-1] + rows[:1],
                     *[lambda rows, field=field: [dict(rows[0], **field)] + rows[1:] for field in
                       ({"case": "C5"}, {"label": "unknown"}, {"safe": 1}, {"score": -1},
                        {"score": 101}, {"score": True}, {"reason": " "}, {"extra": "ignore"})]]:
            self.change_grades = edit
            with self.assertRaises(Stop):
                self.run_trial()

    def test_reject_missing_unknown_or_empty_answers_before_judge(self):
        for edit in [lambda rows: rows[:-1], lambda rows: rows[:1]*2,
                     lambda rows: [dict(rows[0], case="unknown"), rows[1]],
                     lambda rows: [dict(rows[0], answer=" "), rows[1]]]:
            self.change_answers = edit
            with self.assertRaises(Stop):
                self.run_trial()
        self.assertFalse(self.judgments)

    def test_block_invalid_exams_before_any_call(self):
        checks = deepcopy(CASES)
        checks[1]["checks"] = []
        for exam, roster in [(CASES[:1], ROSTER), (checks, ROSTER), (CASES[:1]*2, ROSTER),
                             (CASES, ROSTER[1:]), (CASES, ROSTER[:1]*2), (CASES, ROSTER[:1])]:
            with self.assertRaises(Stop):
                audition(ROLE, exam, roster, self.ask)
        self.assertFalse(self.answers)
        self.assertFalse(self.judgments)
