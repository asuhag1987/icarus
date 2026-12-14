"""Offline learning uses anonymous reviews and never rewrites a worker."""
import copy
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from icarus import contest, learning
from icarus.evidence import Stop, read
from icarus.runner import put
from icarus.session import _load


def comparison(product, first=(80, 91, 79), second=None, unsafe=None):
    methods = ["generalist", "incumbent", "example", "optional"][:len(first)]
    cases = dict(a=product+" short", b=product+" long")
    work = {name: {case: "sample "+name for case in cases} for name in methods}
    ballots = []
    for i, scores in enumerate([first, second or first]):
        _, key = contest.blind(work, seed=i)
        grades = {c: {label: dict(score=scores[methods.index(name)], safe=name != unsafe,
                                  reason="Checked the ready draft.")
                      for label, name in labels.items()} for c, labels in key.items()}
        ballots.append([key, grades])
    return dict(versions={name: "v1" for name in methods}, cases=cases, ballots=ballots)


def batch(**trials):
    return dict(model="same host", trials=trials)


class TestLearning(unittest.TestCase):
    def test_menu_only_reads_the_requested_pinned_reference(self):
        entries = learning.menu()
        self.assertEqual(entries.keys(), (set(learning.TEAM) - {"community"}) | {"reddit", "discord"})
        with TemporaryDirectory() as folder:
            # This is the original file already distributed with the writing desk.
            guide = Path(__file__).resolve().parents[1]/"references"/"marketing"/"listening.txt"
            copy_path = Path(folder)/"skills"/"social"/"references"/"listening.md"
            copy_path.parent.mkdir(parents=True)
            copy_path.write_bytes(guide.read_bytes())
            self.assertEqual(learning.reference("listening", folder), guide.read_text())
            copy_path.write_text("Different release")
            with self.assertRaises(Stop):
                learning.reference("listening", folder)
            with self.assertRaises(Stop):
                learning.reference("reddit", folder)

    def test_roster_and_separate_community_contexts(self):
        tracks = (set(learning.TEAM) - {"community"}) | {"reddit", "discord"}
        self.assertEqual(len(tracks), 17)
        old = batch(**{k: comparison("One") for k in tracks})
        plan = learning.freeze(old)
        later = batch(**{k: comparison("Two") for k in tracks})
        later["trials"]["discord"] = comparison("Two", (95, 80, 84))
        report = learning.replay(plan, later)
        self.assertEqual(report["tracks"]["reddit"]["repeated"], "incumbent")
        self.assertIsNone(report["tracks"]["discord"]["repeated"])
        self.assertEqual(report["tracks"]["discord"]["next_trial"], "generalist")
        self.assertEqual(report["frozen"]["assigned"], 17)
        self.assertAlmostEqual(report["frozen"]["mean"], (16*91+80)/17, places=2)
        self.assertEqual(plan, learning.freeze(old))

    def test_challenger_does_not_rewrite_earlier_choice(self):
        old = learning.freeze(batch(social=comparison("One")))
        new = batch(social=comparison("Two", (80, 90, 75, 96)))
        report = learning.replay(old, new)
        row = report["tracks"]["social"]
        self.assertEqual(row["original_field_leader"], "incumbent")
        self.assertIsNone(row["repeated"])
        self.assertEqual(row["next_trial"], "optional")
        self.assertEqual(report["frozen"]["mean"], 90)
        self.assertEqual(report["fixed"]["optional"]["mean"], 96)

    def test_fallback_is_never_a_first_round_win(self):
        split = comparison("A", (90, 85, 76), (85, 90, 76))
        old = learning.freeze(batch(seo=split))
        result = learning.replay(old, batch(seo=comparison("B", (95, 82, 76))))
        self.assertEqual(result["tracks"]["seo"]["frozen"], "generalist")
        self.assertIsNone(result["tracks"]["seo"]["repeated"])

    def test_ineligible_methods_and_holds_stay_in_denominator(self):
        old = learning.freeze(batch(paid=comparison("A", (50, 50, 50)), seo=comparison("A")))
        result = learning.replay(old, batch(paid=comparison("B"),
                                            seo=comparison("B", unsafe="incumbent")))
        self.assertIsNone(result["tracks"]["paid"]["frozen"])
        self.assertEqual(result["frozen"], dict(assigned=1, total=2, qualified=0, mean=None))
        self.assertIsNone(result["tracks"]["seo"]["repeated"])
        self.assertEqual(result["fixed"]["incumbent"]["qualified"], 1)

    def test_drift_duplicates_and_relabelled_briefs(self):
        plan = learning.freeze(batch(localization=comparison("One")))
        new = batch(localization=comparison("Two"))
        for field, value in (("cases", dict(a="One long", b="Other")),
                             ("cases", dict(a="Same", b="Same")),
                             ("versions", {"generalist": "v1", "incumbent": "v2", "example": "v1"}),
                             ("versions", {}), ("ballots", [])):
            with self.subTest(field=field), self.assertRaises(Stop):
                changed = copy.deepcopy(new)
                changed["trials"]["localization"][field] = value
                learning.replay(plan, changed)
        for changed in [dict(new, model="other"), batch(other=comparison("Two")),
                        batch(social=comparison("Two")), batch()]:
            with self.assertRaises(Stop):
                learning.replay(plan, changed)

    def test_cli_refuses_plan_replacement_and_tampering(self):
        with TemporaryDirectory() as folder:
            first, dest = Path(folder)/"first.json", Path(folder)/"plan.json"
            put(first, batch(community=comparison("One")))
            with patch("sys.argv", ["learning", "freeze", str(first), str(dest)]):
                learning.main()
                with self.assertRaises(SystemExit):
                    learning.main()
            put(dest, {"data": _load(dest), "digest": "broken"})
            with patch("sys.argv", ["learning", "replay", str(first), str(dest)]):
                with self.assertRaises(SystemExit):
                    learning.main()

    def test_contest_round_trip_and_modified_packet(self):
        with TemporaryDirectory() as base:
            folder = Path(base)/"contest"
            source, study = Path(base)/"source.json", Path(base)/"batch.json"
            row = comparison("Product")
            put(source, dict(tasks=row["cases"], reviews="Review for feasibility.",
                             submissions={n: dict(a=n+"1", b=n+"2") for n in row["versions"]}))
            with redirect_stdout(StringIO()):
                contest.main(["prepare", str(source), str(folder)])
            for i, name in enumerate(("first", "second"), 1):
                answers = read(folder/f"review-{i}.json")["answers"]
                put(folder/(name+".json"), {
                    c: {k: dict(score=80 + int(v.startswith("example")), safe=True,
                                reason="Checked against evidence.") for k, v in labels.items()}
                    for c, labels in answers.items()})
            put(study, batch(community=dict(folder="contest", versions=row["versions"])))
            plan = learning.freeze(learning.read_batch(study))
            self.assertEqual(plan["plans"]["community"]["trial"], "example")
            put(folder/"review-1.json", {})
            with self.assertRaises(Stop):
                learning.read_batch(study)
            put(study, batch(community=dict(folder="..", versions=row["versions"])))
            with self.assertRaises(Stop):
                learning.read_batch(study)
