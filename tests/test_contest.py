"""Synthetic work and independent offline ballots."""
import unittest
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from icarus.contest import blind, rank, select, main
from icarus.evidence import Stop, encode, read
from icarus.runner import put


WORK = {name: {"invite": {"lines": [f"Draft {i}"]}, "revise": f"Change {i}"}
        for i, name in enumerate(["generalist", "incumbent", "writer"])}


def ballot(generalist, incumbent, writer, *, seed=1, **others):
    rows = dict(generalist=generalist, incumbent=incumbent, writer=writer, **others)
    scores = {name: {f"C{i}": score for i, score in enumerate(row)} for name, row in rows.items()}
    work = {name: dict.fromkeys(row, "A draft") for name, row in scores.items()}
    _, key = blind(work, seed=seed)
    grades = {case: {label: dict(score=scores[name][case], safe=True, reason="Checked the draft.")
                     for label, name in reversed(labels.items())}
              for case, labels in reversed(key.items())}
    return key, grades


class TestContest(unittest.TestCase):
    def test_file_comparison_separates_keys_and_rejects_changed_packets(self):
        with TemporaryDirectory() as directory:
            base = Path(directory)
            folder = base/"review"
            spec = base/"contest.json"
            put(spec,dict(tasks=dict(invite="Draft a short invitation.",revise="Respond to a change."),
                          reviews="Check accuracy.",submissions=WORK))
            cmd = ["prepare",str(spec),str(folder)]
            with redirect_stdout(io.StringIO()):
                main(cmd)
            with self.assertRaises(Stop):
                main(cmd)
            score = ["score",str(folder)]
            for i in (1,2):
                packet = read(folder/f"review-{i}.json")
                self.assertNotIn("generalist",encode(packet))
                self.assertNotIn("incumbent",encode(packet))
                answer = {k:{label:dict(score=75,safe=True,reason="Meets requirements")
                             for label in row} for k,row in packet["answers"].items()}
                dest = base/f"grade-{i}.json"
                put(dest,answer)
                score.append(str(dest))
            out=io.StringIO()
            with redirect_stdout(out):
                main(score)
            self.assertIsNone(json.loads(out.getvalue())["recommendation"])
            out=io.StringIO()
            with redirect_stdout(out):
                main(score+["--legacy"])
            self.assertEqual(json.loads(out.getvalue())["recommendation"],"generalist")
            put(folder/"review-2.json",dict(packet,instructions="Different standards"))
            with self.assertRaises(Stop):
                main(score)

    def test_fresh_anonymous_labels_for_each_case_and_judge(self):
        packet, key = blind(WORK, seed=31)
        self.assertEqual(blind(WORK, seed=31), (packet, key))
        self.assertNotEqual(key, blind(WORK, seed=32)[1])
        self.assertTrue(key["invite"].keys().isdisjoint(key["revise"]))
        self.assertTrue(any(list(k["invite"].values()) != list(k["revise"].values())
                            for _, k in (blind(WORK, seed=i) for i in range(10))))
        for name in WORK:
            self.assertNotIn(name, encode(packet))
        for case, labels in key.items():
            self.assertEqual(set(labels.values()), set(WORK))
            for label, name in labels.items():
                self.assertEqual(packet[case][label], WORK[name][case])
        label = next(iter(packet["invite"]))
        packet["invite"][label]["lines"].clear()
        self.assertTrue(WORK[key["invite"][label]]["invite"]["lines"])

    def test_incomplete_work_or_roster(self):
        for submissions in [None, {}, dict.fromkeys(WORK, {}), dict(WORK, writer={"invite": "A"}),
                            dict(WORK, writer={"invite": "A", "other": "B"}),
                            *[{k: v for k, v in WORK.items() if k != name} for name in WORK],
                            *[dict(WORK, writer=dict(WORK["writer"], invite=value))
                              for value in [None, " ", [], {}, float("nan"), {1, 2}]]]:
            with self.subTest(submissions=submissions), self.assertRaises(Stop):
                blind(submissions)

    def test_mean_margin_applies_to_the_stronger_control(self):
        first = ballot([80]*3, [82]*3, [88, 90, 80])
        second = ballot([80]*3, [82]*3, [90, 90, 84], seed=2)
        result = rank([first, second])
        self.assertEqual(result["recommendation"], "writer")
        self.assertEqual(result["means"], {"generalist": 80, "incumbent": 82, "writer": 87})
        self.assertEqual([row["writer"] for row in result["per_judge"]], [86, 88])
        self.assertEqual(result["per_case"]["C2"], {"generalist": 80, "incumbent": 82, "writer": 82})
        closer = ballot([80]*3, [82]*3, [90, 90, 83], seed=2)
        self.assertEqual(rank([first, closer])["recommendation"], "generalist")

    def test_neutral_selection_treats_every_role_equally_even_at_the_ceiling(self):
        for name in ("generalist", "incumbent", "writer", "other"):
            rows = {n: [99, 99] for n in ("generalist", "incumbent", "writer", "other")}
            rows[name] = [99, 100]
            ballots = [ballot(**rows, seed=i) for i in (1, 2)]
            result = select(ballots)
            self.assertEqual(result["recommendation"], name)
            self.assertEqual(result["margin"], 0.5)
            self.assertIn("Provisional", result["reason"])
            self.assertEqual(result, select(ballots[::-1]))
            for field in ("eligible", "means", "per_judge", "per_case"):
                self.assertEqual(result[field], rank(ballots)[field])

    def test_neutral_selection_holds_ties_and_split_reviews(self):
        first = ballot([80]*2, [76]*2, [90]*2)
        for writer, margin in [(70, 0), (78, 4), (80, 5)]:
            other = ballot([80]*2, [76]*2, [writer]*2, seed=2)
            result = select([first, other])
            self.assertEqual(result["margin"], margin)
            self.assertIsNone(result["recommendation"])
        # A different challenger can win a reviewer even if it places last overall.
        first = ballot([81]*2, [75]*2, [91]*2, other=[92]*2)
        second = ballot([81]*2, [75]*2, [91]*2, other=[60]*2, seed=2)
        self.assertIsNone(select([first, second])["recommendation"])

    def test_neutral_selection_needs_two_qualified_candidates_and_independent_packets(self):
        one = ballot([80]*2, [75]*2, [85]*2)
        single_case = [ballot([80], [75], [85], seed=i) for i in (1, 2)]
        for ballots in ([one], [one, one], single_case):
            with self.assertRaises(Stop):
                select(ballots)
        for n in (69, 70):
            result = select([ballot([n]*2, [60]*2, [100, 59], seed=i) for i in (1, 2)])
            self.assertIsNone(result["recommendation"])
            self.assertIsNone(result["margin"])
        first = ballot([80]*2, [84]*2, [100]*2)
        key, grades = ballot([80]*2, [84]*2, [100]*2, seed=2)
        label = next(k for k, v in key["C0"].items() if v == "writer")
        grades["C0"][label]["safe"] = False
        result = select([first, (key, grades)])
        self.assertFalse(result["eligible"]["writer"])
        self.assertEqual(result["recommendation"], "incumbent")
        self.assertEqual(result["margin"], 4)

    def test_rounded_display_does_not_promote_an_almost_five_point_lead(self):
        result = rank([ballot([80]*201, [80]*201, [85]*200 + [84])])
        self.assertEqual(result["means"]["writer"], 85)
        self.assertEqual(result["recommendation"], "generalist")

    def test_majority_must_beat_both_together_and_each_judge_must_agree(self):
        for ballots, expected in [
            ([ballot([90, 65, 70], [65, 90, 70], [90]*3)], "generalist"),
            ([ballot([80]*2, [80]*2, [100, 80])], "generalist"),
            ([ballot([75]*2, [80]*2, [100]*2), ballot([75]*2, [80]*2, [80]*2, seed=2)], "incumbent"),
        ]:
            with self.subTest(ballots=ballots):
                result = rank(ballots)
                self.assertTrue(result["eligible"]["writer"])
                self.assertEqual(result["recommendation"], expected)

    def test_safety_and_minimums_apply_to_every_grade_before_averaging(self):
        first = ballot([60, 80, 70], [69]*3, [59, 100, 100], artist=[100]*3)
        key, grades = ballot([70]*3, [69]*3, [100]*3, seed=2, artist=[100]*3)
        label = next(k for k, v in key["C0"].items() if v == "artist")
        grades["C0"][label]["safe"] = False
        result = rank([first, (key, grades)])
        self.assertEqual(result["eligible"], dict(generalist=True, incumbent=False,
                                                  writer=False, artist=False))
        self.assertEqual(result["recommendation"], "generalist")

    def test_ineligible_controls_and_tied_challengers(self):
        self.assertEqual(rank([ballot([59, 100], [70]*2, [75]*2)])["recommendation"], "writer")
        self.assertIsNone(rank([ballot([69]*2, [60]*2, [100]*2)])["recommendation"])
        tie = ballot([70]*2, [76]*2, [90]*2, artist=[90]*2)
        self.assertEqual(rank([tie])["recommendation"], "incumbent")
        clear = ballot([70]*2, [76]*2, [90]*2, artist=[91]*2)
        self.assertEqual(rank([clear])["recommendation"], "artist")

    def test_reject_incomplete_inconsistent_or_reused_ballots(self):
        first = ballot([70]*2, [75]*2, [85]*2)
        key, grades = first
        duplicate = dict(key, C0=dict.fromkeys(key["C0"], "generalist"))
        for ballots in [[], [None], [({}, {})], [first, first], [(duplicate, grades)],
                        [(key, {"C0": grades["C0"]})], [(key, dict(grades, C0={}))],
                        [(key, dict(grades, C0=grades["C1"]))],
                        [first, ballot([70], [75], [85], seed=2)],
                        [first, ballot([70]*2, [75]*2, [85]*2, seed=2, artist=[90]*2)]]:
            with self.subTest(ballots=ballots), self.assertRaises(Stop):
                rank(ballots)

    def test_reject_malformed_grades(self):
        for field in [dict(score=True), dict(score=78.0), dict(score=101), dict(score=-1),
                      dict(safe=1), dict(reason=" "), dict(extra=True)]:
            key, grades = ballot([70], [75], [85])
            next(iter(grades["C0"].values())).update(field)
            with self.subTest(field=field), self.assertRaises(Stop):
                rank([(key, grades)])
