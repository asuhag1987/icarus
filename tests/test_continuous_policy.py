"""Fictional, completed cohorts. No private work or model responses."""
from random import Random
from unittest import TestCase

from icarus.continuous import policy
from icarus.evidence import Stop


def cohort(tick, arm, n, retained):
    return dict(arm=arm, tick=tick, exposures=n, starts=n, paid=n, retained=retained)


def paired(values):
    return [cohort(t, arm, 400, count) for t, pair in enumerate(values)
            for arm, count in zip(("plain", "method"), pair)]


class Policy(TestCase):
    arms = ["plain", "method"]

    def test_controls_and_candidate_set(self):
        for strategy in policy.STRATEGIES:
            self.assertEqual(policy.choose(["plain"], [], Random(3), strategy=strategy), "plain")
            self.assertEqual(policy.choose(self.arms, [], Random(3), strategy=strategy),
                             policy.choose(self.arms, [], Random(3), strategy=strategy))
        history = [cohort(1, "removed", 400, 400), cohort(2, "method", 400, 10)]
        self.assertEqual(policy.choose(self.arms, history, Random(7), strategy="plain"), "plain")
        self.assertEqual(policy.choose(self.arms, history, Random(7), strategy="greedy"), "plain")
        self.assertIn(policy.choose(self.arms, history, Random(7)), self.arms)
        for arms in ([], ["plain", "plain"], ["other"], ["plain", ""]):
            with self.assertRaises(Stop):
                policy.choose(arms, [], Random(7))
        with self.assertRaises(Stop):
            policy.choose(self.arms, [], Random(7), strategy="invalid")

    def test_incomplete_data_and_duplicate_cohorts_cannot_train(self):
        good = cohort(1, "method", 400, 2)
        for bad in [dict(good, starts=3), dict(good, paid=1), dict(good, retained=None),
                    dict(good, retained=-1), dict(good, tick=1.0), dict(good, retained=True), {}]:
            with self.assertRaises(Stop):
                policy.choose(self.arms, [bad], Random(1))
        with self.assertRaises(Stop):
            policy.choose(self.arms, [good, good], Random(1))

    def test_batched_beta_counts_discount_chosen_and_idle_methods_by_age(self):
        class Samples:
            def __init__(self):
                self.params = []

            def betavariate(self, a, b):
                self.params.append((a, b))
                return a / (a + b)

        # A high-click, high-volume arm has a worse retained rate.
        history = [cohort(1, "plain", 400, 10), cohort(3, "method", 100, 8)]
        for strategy, discount in [("adaptive", policy.DISCOUNT**2), ("alternate", 1)]:
            rng = Samples()
            self.assertEqual(policy.choose(self.arms, history, rng, strategy=strategy), "method")
            self.assertAlmostEqual(rng.params[0][0], 1 + discount * 10)
            self.assertAlmostEqual(rng.params[0][1], 1 + discount * 390)
            self.assertEqual(rng.params[1], (9, 93))
        self.assertEqual(policy.choose(self.arms, history, Random(5), strategy="greedy"), "method")

    def test_nominations_require_recent_repeats_and_prefer_plain_on_ties(self):
        self.assertEqual(policy.recommend(self.arms, []), "plain")
        self.assertEqual(policy.recommend(self.arms, paired([(2, 2)]*10)), "plain")
        self.assertEqual(policy.recommend(self.arms, paired([(1, 4)]*2)), "plain")
        self.assertEqual(policy.recommend(self.arms, paired([(1, 4)]*3)), "method")
        old = paired([(2, 10)]*10)
        self.assertEqual(policy.recommend(self.arms, old+[cohort(100, "plain", 400, 1)]), "plain")

    def test_holdout_requires_matched_exposures_repeated_wins_and_total_gain(self):
        strong = paired([(1, 5)]*12)
        self.assertTrue(policy.confirm("method", strong))
        self.assertFalse(policy.confirm("plain", strong))
        self.assertFalse(policy.confirm("method", strong[:-1]))
        self.assertFalse(policy.confirm("method", strong+strong))
        self.assertFalse(policy.confirm("method", strong[:8]))
        self.assertFalse(policy.confirm("method", [dict(strong[0], exposures=401), *strong[1:]]))
        self.assertFalse(policy.confirm("method", paired([(5, 5)]*12)))
        # A large aggregate gain can still fail the repeatability test.
        self.assertFalse(policy.confirm("method", paired([(1, 9)]*8 + [(3, 1)]*4)))
        # Eleven wins meet the sign criterion, but one big loss makes the
        # aggregate worse. The SkillOpt gate must still reject the candidate.
        self.assertFalse(policy.confirm("method", paired([(1, 2)]*11 + [(20, 0)])))

    def test_recovers_after_an_unannounced_reversal_with_delayed_feedback(self):
        def run(strategy):
            rng = Random(204)
            history = []
            for tick in range(140):
                available = history[:max(0, tick - 3)]
                arm = policy.choose(self.arms, available, rng, strategy=strategy)
                strong = (tick < 70) == (arm == "plain")
                history.append(cohort(tick, arm, 400, 7 if strong else 1))
            return sum(r["retained"] for r in history)

        score = run("adaptive")
        for strategy in ("plain", "greedy", "uniform", "alternate"):
            self.assertGreater(score, run(strategy))
