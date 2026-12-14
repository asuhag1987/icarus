"""Allocate fictional, equal-cost opportunities within one role and context.

Adapted from River's ThompsonSampling and proba.Beta (BSD-3-Clause, river developers)
https://github.com/online-ml/river/tree/545241f3dd0b2c125e9caeeffbeedf75331103d4/river
and SMPyBandits' DiscountedThompson and DiscountedBeta (MIT, Lilian Besson)
https://github.com/SMPyBandits/SMPyBandits/tree/012fc13a9d82e361930fdf701dfff9a91439d60c/SMPyBandits/Policies
Use batched binary counts, elapsed assignment time across all arms, and one
caller-supplied RNG. See Raj & Kalyani https://arxiv.org/abs/1707.09727.

_skillopt_gate.py is an unchanged copy of Microsoft's SkillOpt-Sleep gate
https://github.com/microsoft/SkillOpt/blob/002710aaaaa7ba86391c615ea4d40b06b45c551a/skillopt_sleep/gate.py
See licenses/continual-{River,SMPyBandits,SkillOpt}.txt.
"""
from math import comb
from random import Random

from ..evidence import need, nonempty
from ._skillopt_gate import evaluate_gate


STRATEGIES = ("switch", "adaptive", "alternate", "greedy", "uniform", "plain")
# SMPyBandits' short-horizon default. A batch has half weight after ~14 ticks.
DISCOUNT = 0.95


def _valid(row):
    try:
        arm, tick, n = row["arm"], row["tick"], row["exposures"]
        starts, paid, retained = row["starts"], row["paid"], row["retained"]
    except (TypeError, KeyError):
        return False
    return (isinstance(arm, str) and bool(arm.strip()) and type(tick) is int and tick >= 0
            and type(n) is int and n > 0
            and type(starts) is int and type(paid) is int and type(retained) is int
            and n >= starts >= paid >= retained >= 0)


def _check_arms(arms):
    need(arms and all(map(nonempty, arms)) and len(set(arms)) == len(arms) and "plain" in arms,
         "Supply distinct available methods including plain.")


def _counts(arms, history, discount):
    seen = set()
    latest = 0
    for row in history:
        need(_valid(row), "Expected a completed acquisition cohort.")
        key = row["tick"], row["arm"]
        need(key not in seen, "Repeated acquisition cohort.")
        seen.add(key)
        if row["tick"] > latest:
            latest = row["tick"]
    totals = {arm: [0, 0, 0, 0] for arm in arms}
    for row in history:
        if row["arm"] in totals:
            # Decay all arms by the same clock, including arms not recently used.
            weight = discount ** (latest - row["tick"])
            stats = totals[row["arm"]]
            stats[0] += weight * row["retained"]
            stats[1] += weight * row["exposures"]
            stats[2] += weight
            stats[3] += 1
    return totals


def choose(arms: list[str], history: list[dict], rng: Random, *, strategy="adaptive") -> str:
    """Draw the next method using only mature, non-holdout acquisition cohorts."""
    need(strategy in STRATEGIES, "Unknown selection strategy.")
    _check_arms(arms)
    if strategy == "plain":
        return "plain"
    if strategy == "uniform":
        return rng.choice(arms)
    counts = _counts(arms, history, DISCOUNT if strategy == "adaptive" else 1)
    if strategy == "greedy":
        # Give every method a chance, then prefer the largest observed rate.
        unseen = [arm for arm in arms if not counts[arm][1]]
        if unseen:
            return rng.choice(unseen)
        rates = {arm: s[0] / s[1] for arm, s in counts.items()}
        best = max(rates.values())
        return rng.choice([arm for arm in arms if rates[arm] == best])

    def sample(arm):
        wins, exposures, _, _ = counts[arm]
        return rng.betavariate(1 + wins, 1 + (exposures - wins))

    return max(arms, key=sample)


def recommend(arms: list[str], history: list[dict]) -> str:
    """Nominate one method for separate confirmation, never for live use."""
    _check_arms(arms)
    counts = _counts(arms, history, DISCOUNT)
    rates = {"plain": 0.0}
    for arm, (wins, exposures, weight, batches) in counts.items():
        if batches >= 3 and weight >= 2:
            rates[arm] = wins / exposures
    return max(rates, key=rates.get)


def confirm(arm: str, holdout: list[dict]) -> bool:
    """Screen one frozen nominee against plain on a fixed independent sample.

    For each tick, supply a mature, equal-sized cohort per method. The caller
    must keep these cohorts out of training and avoid repeated peeking. The
    one-sided exact sign test screens repeatability across matched ticks.
    SkillOpt also requires a strict gain in total retained per exposure.
    """
    if not nonempty(arm) or arm == "plain":
        return False
    by_arm = {arm: {}, "plain": {}}
    for row in holdout:
        if not _valid(row) or row["arm"] not in by_arm:
            return False
        ticks = by_arm[row["arm"]]
        if row["tick"] in ticks:
            return False
        ticks[row["tick"]] = row
    candidate, control = by_arm[arm], by_arm["plain"]
    if candidate.keys() != control.keys():
        return False
    wins = losses = successes = baseline = exposures = 0
    for tick, row in candidate.items():
        other = control[tick]
        if row["exposures"] != other["exposures"]:
            return False
        wins += row["retained"] > other["retained"]
        losses += row["retained"] < other["retained"]
        successes += row["retained"]
        baseline += other["retained"]
        exposures += row["exposures"]
    n = wins + losses
    if n < 8 or 20 * sum(comb(n, k) for k in range(wins, n + 1)) > 2**n:
        return False
    reference = baseline / exposures
    result = evaluate_gate(arm, successes / exposures, "plain", reference,
                           "plain", reference, 0, 1)
    return result.action == "accept_new_best"


def changed(history):
    """Test for a shift after the newest mature observation. Return a restart tick.

    Adapted from SMPyBandits GLR_UCB.py, Bernoulli GLR variant 0, under the
    MIT license cited above. Scan geometric batch boundaries and restart only
    this assignment. The threshold is a simulation tuning choice.
    """
    from math import log
    recent = [r for r in history if r["arm"] == history[-1]["arm"]]
    n = len(recent)
    if n < 8:
        return None

    def likelihood(k, total):
        if k == 0 or k == total:
            return 0.
        return k * log(k / total) + (total - k) * log((total - k) / total)

    wins = sum(row["retained"] for row in recent)
    count = sum(row["exposures"] for row in recent)
    threshold = log(3 * n**1.5 / .05)
    for size in (4, 8, 16, 32):
        if n < size + 4:
            break
        later = recent[-size:]
        k = sum(row["retained"] for row in later)
        m = sum(row["exposures"] for row in later)
        gain = likelihood(k, m) + likelihood(wins-k, count-m) - likelihood(wins, count)
        if gain >= threshold:
            return later[0]["tick"]
    return None
