"""Compare policies on identical synthetic opportunities, apart from training a study."""
from statistics import mean

from ..evidence import need
from ..learning import menu
from . import engine, market, policy


def compare(records, seeds=12, start_seed=100):
    need(type(seeds) is int and 1 <= seeds <= 200, "Choose 1 to 200 independent markets.")
    arms = {k: engine.pool(k, records, v["sha256"], {}, set(), 1)[0] for k, v in menu().items()}
    periods = 4 * engine.BLOCK
    report = dict(simulated=True, seeds=seeds, start_seed=start_seed, periods=periods, delay=engine.LAG,
                  tracks=len(arms), scenarios={})
    for scenario, change in (("stable", None), ("reversal", periods//2)):
        scores = {strategy: [] for strategy in policy.STRATEGIES}
        for seed in range(start_seed, start_seed+seeds):
            measures = {strategy: [] for strategy in scores}
            for track, options in arms.items():
                for strategy in scores:
                    # Identical candidate sets throughout. Every policy sees only its own
                    # finished results. Score the pending tail only after choices are final.
                    state, trail = engine.play(track, options, seed, 0, periods, {},
                                               strategy=strategy, change=change)
                    completed = trail["matured"] + [
                        market.observe(track, p["arm"], p["tick"], seed, change=change)
                        for p in state["pending"]]
                    measures[strategy].extend(completed)
            for strategy, rows in measures.items():
                scores[strategy].append(dict(engine.totals(rows), last40=sum(
                    r["retained"] for r in rows if r["tick"] >= periods-engine.BLOCK)))
        report["scenarios"][scenario] = {
            method: dict(**{k: round(mean(r[k] for r in runs), 2) for k in runs[0]},
                         wins_vs_plain=sum(r["retained"] > control["retained"]
                                           for r, control in zip(runs, scores["plain"])))
            for method, runs in scores.items()}
    return report
