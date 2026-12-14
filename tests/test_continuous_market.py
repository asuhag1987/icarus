"""Independent fictional cohorts for controlled acquisition experiments."""
import unittest

from icarus.continuous.market import SIGNALS, observe
from icarus.evidence import Stop
from icarus.learning import menu


class MarketTests(unittest.TestCase):
    def test_every_assignment_has_a_matched_funnel(self):
        self.assertEqual(SIGNALS.keys(), menu().keys())
        self.assertEqual(len(set(SIGNALS.values())), 17)
        for track in SIGNALS:
            with self.subTest(track=track):
                rows = [observe(track, arm, 4, 1) for arm in ("plain", "a"*64, "b"*64)]
                self.assertEqual(len({(r["exposures"], r["cash_cents"], r["minutes"])
                                      for r in rows}), 1)
                for row in rows:
                    self.assertEqual(set(row), {"arm", "tick", "exposures", "role_signal",
                                               "starts", "paid", "retained", "cash_cents", "minutes"})
                    self.assertTrue(all(type(v) is int and v >= 0 for k, v in row.items()
                                        if k != "arm"))
                    self.assertTrue(row["exposures"] >= row["role_signal"] >= row["starts"]
                                    >= row["paid"] >= row["retained"])
                    self.assertEqual(row["tick"], 4)

    def test_replay_and_independent_holdout(self):
        def series(seed, sample, ticks):
            return [observe("discord", "plain", t, seed, sample=sample) for t in ticks]
        ticks = range(8)
        work = series(21, "work", ticks)
        self.assertNotEqual(work, series(21, "test", ticks))
        self.assertNotEqual(work, series(22, "work", ticks))
        self.assertEqual(work, series(21, "work", reversed(ticks))[::-1])
        work[0]["retained"] = 401
        self.assertNotEqual(work, series(21, "work", ticks))

    def test_unannounced_change_can_reverse_the_winner_without_moving_the_proxy(self):
        arms = ("plain", "a"*64)
        winners, misleading, reversals = set(), 0, 0
        for track in SIGNALS:
            def totals(arm, change):
                rows = [observe(track, arm, t, 11, change=change) for t in range(8, 32)]
                return (sum(r["retained"] for r in rows), sum(r["role_signal"] for r in rows))

            self.assertEqual(observe(track, "plain", 7, 11, change=8),
                             observe(track, "plain", 7, 11, change=None))
            (a, clicks_a), (b, clicks_b) = [totals(arm, None) for arm in arms]
            (c, later_a), (d, later_b) = [totals(arm, 8) for arm in arms]
            self.assertEqual((clicks_a, clicks_b), (later_a, later_b))
            if a != b:
                winners.add(arms[0] if a > b else arms[1])
            misleading += (clicks_a - clicks_b) * (a - b) < 0
            reversals += (a - b) * (c - d) < 0
        self.assertEqual(winners, set(arms))
        self.assertGreater(misleading, 0)
        self.assertGreater(reversals, 0)

    def test_rejects_ambiguous_experiment_identity(self):
        for overrides in (dict(tick=-1), dict(seed=True), dict(tick=True), dict(change=-1),
                          dict(sample="  "), dict(arm="latest"), dict(track="unknown")):
            with self.subTest(overrides=overrides), self.assertRaises(Stop):
                observe(**dict(dict(track="reddit", arm="plain", tick=2, seed=3), **overrides))
