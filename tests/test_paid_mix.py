"""Outside numerical work sample, independent counterexamples and handoff."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from icarus import work
from icarus.evidence import Stop, read
from icarus.operators.mix import compare
from icarus.session import _load

DEMO = Path(__file__).resolve().parents[1]/"examples"/"paid-mix.json"


def rates(a, b):
    return dict(A=dict(first_uses=a[0], visitors=a[1]), B=dict(first_uses=b[0], visitors=b[1]))


class PaidMix(TestCase):
    def test_gomarble_011_numeric_targets_and_offline_restart(self):
        with TemporaryDirectory() as root:
            job = work.Work.start(root, read(DEMO))
            self.assertEqual(job.advance(), [])
            result = _load(job.folder/"report.json")["results"][0]
            self.assertEqual(job.advance(), [])
            self.assertFalse(result["challenge"])
            body = result["artifacts"][0]["body"]
            for part in ("0.7822%", "0.9482%", "+21.2%", "0.6702%", "-14.3%",
                         "4 of 5", "94.3%", "lvqidlxckg_XV_QV_b2 (88.0% to 71.0%)",
                         "improvement disappears"):
                self.assertIn(part, body)
            self.assertIn("-14.3%", (job.folder/"Work.html").read_text(encoding="utf-8"))

    def test_opposite_reversal_and_invariance_to_key_order(self):
        case = dict(metric="first_use_rate", complete=True, comparable=True,
                    before=rates((90,900),(1,100)), after=rates((11,100),(18,900)))
        result = compare(case)
        self.assertIn("9.1000% to 2.9000%",result["finding"])
        self.assertIn("10.1000%",result["finding"])
        self.assertIn("decline disappears", result["finding"])
        self.assertEqual(compare(dict(case, after=dict(reversed(list(case["after"].items()))))), result)

    def test_zero_denominator_never_imputed(self):
        case = dict(metric="first_use_rate", complete=True, comparable=True,
                    before=rates((0,12),(0,10)), after=rates((1,12),(3,10)))
        self.assertIn("undefined from zero",compare(case)["finding"])
        for invalid in (dict(before={}), dict(comparable=False), dict(complete=1), dict(metric=[]),
                        dict(after=rates((0,0),(1,1))), dict(after=rates((2,1),(1,1))),
                        dict(after=rates((True,3),(1,1))), dict(after={"A":case["after"]["A"]})):
            with self.subTest(change=invalid), self.assertRaises(Stop):
                compare(dict(case, **invalid))

    def test_round_half_up_and_show_positive_subcent_costs(self):
        old = dict(A=dict(starts=2,spend_usd=5.35))
        new = dict(A=dict(starts=9,spend_usd=0.01))
        answer = compare(dict(metric="cost_per_start", before=old, after=new,
                              complete=True, comparable=True))
        self.assertIn("USD 2.68 to under USD 0.01",answer["finding"])

    def test_change_entirely_from_mix_shows_no_underlying_gain(self):
        case = dict(metric="cost_per_start", complete=True, comparable=True,
                    before=dict(A=dict(starts=2,spend_usd=4),B=dict(starts=4,spend_usd=4)),
                    after=dict(A=dict(starts=1,spend_usd=2),B=dict(starts=6,spend_usd=6)))
        result = compare(case)
        self.assertIn("improvement disappears",result["finding"])
        # The existing expansion policy permits stable performance.
        self.assertTrue(result["mix_check_passed"])

    def test_all_zero_starts_have_no_invented_price(self):
        rows = dict(A=dict(starts=0, spend_usd=3))
        result = compare(dict(metric="cost_per_start", before=rows, after=rows,
                              complete=True, comparable=True))
        self.assertIn("zero starts",result["finding"])
        self.assertFalse(result["mix_check_passed"])
