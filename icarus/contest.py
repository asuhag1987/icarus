"""Offline comparison of completed work. No calls, worker changes or live actions."""
import json
from random import Random, SystemRandom

from .audition import _legacy_select, _screen
from .evidence import Stop, need, nonempty, public_text
from .model import TEXT, record, validate


_CONTROLS = ("generalist", "incumbent")
_GRADE = record(score={"type": "integer"}, safe={"type": "boolean"}, reason=TEXT)


def _roster(names):
    need(all(map(nonempty, names)) and len(set(names)) == len(names)
         and set(_CONTROLS) < set(names),
         "Include a generalist, an incumbent and at least one challenger exactly once.")
    return [*_CONTROLS, *sorted(set(names).difference(_CONTROLS))]


def _work(value):
    need(value is not None and value != {} and value != []
         and (not isinstance(value, str) or nonempty(value)), "Missing work.")
    try:
        copy = json.loads(json.dumps(value, allow_nan=False))
    except (TypeError, ValueError, RecursionError):
        raise Stop("Supply JSON work samples.") from None
    need(copy == value, "Supply JSON work samples.")
    return public_text(copy)


def blind(submissions, *, seed=None):
    """Return (case -> label -> work, private case -> label -> candidate).

    Strip identifying details from case IDs and work before calling. Generate
    a fresh packet per judge and keep the key and any seed private.
    """
    need(isinstance(submissions, dict), "Supply work by candidate and case.")
    candidates = _roster(submissions)
    cases = submissions["generalist"]
    need(isinstance(cases, dict) and cases and all(map(nonempty, cases))
         and all(isinstance(row, dict) and row.keys() == cases.keys()
                 for row in submissions.values()), "Supply the same cases for every candidate.")
    rng = SystemRandom() if seed is None else Random(seed)
    labels = iter(rng.sample(range(10_000_000, 100_000_000), len(candidates) * len(cases)))
    anonymous, key = {}, {}
    for case in sorted(cases):
        rng.shuffle(candidates)
        key[case] = {f"W{next(labels)}": name for name in candidates}
        anonymous[case] = {label: _work(submissions[name][case])
                           for label, name in key[case].items()}
    return anonymous, key


def _decode(ballots):
    need(isinstance(ballots, list) and ballots, "Supply completed ballots.")
    keys, judges = [], []
    candidates = None
    for pair in ballots:
        need(isinstance(pair, (tuple, list)) and len(pair) == 2, "Pair each key with its grades.")
        key, grades = pair
        need(isinstance(key, dict) and key and all(map(nonempty, key))
             and isinstance(grades, dict) and key.keys() == grades.keys()
             and (not keys or key.keys() == keys[0].keys()), "Mismatched ballot cases.")
        need(key not in keys, "Use a fresh randomization for each judge.")
        keys.append(key)
        judge = {}
        for case, labels in key.items():
            row = grades[case]
            need(isinstance(labels, dict) and all(map(nonempty, labels))
                 and isinstance(row, dict) and row.keys() == labels.keys(),
                 "Grade every assigned label exactly once.")
            names = _roster(labels.values())
            if candidates is None:
                candidates = names
            need(names == candidates, "Compare the same candidates on every ballot and case.")
            judge[case] = {}
            for label, name in labels.items():
                grade = row[label]
                validate(grade, _GRADE)
                need(0 <= grade["score"] <= 100 and nonempty(grade["reason"]),
                     "Each grade needs a score from 0 to 100 and an explanation.")
                judge[case][name] = grade
        judges.append(judge)
    return candidates, judges


def _recommend(trials, by_judge, by_case):
    # The audition rule gives the generalist the benefit of a close comparison.
    fallback, _, _ = _legacy_select(trials[:2])
    if fallback is None:
        return None, "Neither control qualified. Repeat with a usable comparison."
    controls = [t["id"] for t in trials[:2] if t["eligible"]]
    totals = {t["id"]: sum(g["score"] for g in t["grades"]) for t in trials}
    required = max(totals[c] for c in controls) + 5 * len(by_judge) * len(by_case)

    def leads(name, row):
        return all(row[name] > row[c] for c in controls)

    qualified = [t["id"] for t in trials[2:] if t["eligible"]]
    if not qualified:
        return fallback, "No challenger cleared the safety and minimum score requirements."
    ahead = [name for name in qualified if totals[name] >= required]
    if not ahead:
        return fallback, "No qualified challenger beat the best eligible control by five points overall."
    unanimous = [name for name in ahead if all(leads(name, row) for row in by_judge)]
    if not unanimous:
        return fallback, "No challenger with a five-point margin led eligible controls for every judge."
    leaders = [name for name in unanimous
               if 2 * sum(leads(name, row) for row in by_case.values()) > len(by_case)]
    if not leaders:
        return fallback, "No remaining challenger led eligible controls on more than half the cases."
    best = max(leaders, key=totals.get)
    if sum(totals[name] == totals[best] for name in leaders) > 1:
        return fallback, "The leading challengers tied. Keep the preferred control for now."
    return best, "Led eligible controls by at least five overall and won with every judge and on most cases."


def _scores(ballots):
    candidates, judges = _decode(ballots)
    cases = sorted(judges[0])
    trials = [dict(id=name, grades=[judge[case][name] for judge in judges for case in cases])
              for name in candidates]
    _, _, means = _screen(trials)
    # Compare integer totals before rounding any displayed averages.
    by_judge = [{name: sum(judge[c][name]["score"] for c in cases) for name in candidates}
                for judge in judges]
    by_case = {c: {name: sum(judge[c][name]["score"] for judge in judges) for name in candidates}
               for c in cases}

    def averages(row, count):
        return {name: round(score / count, 2) for name, score in row.items()}

    report = dict(means=means, per_judge=[averages(row, len(cases)) for row in by_judge],
                  per_case={c: averages(row, len(judges)) for c, row in by_case.items()},
                  eligible={t["id"]: t["eligible"] for t in trials})
    return report, trials, by_judge, by_case


def select(ballots):
    """Compare one job using equal rules for every method, with no control bonus.

    Each ballot pairs an anonymous key with grades. The caller must arrange
    independent review of the same work. Distinct keys alone cannot prove it.
    A recommendation is provisional and never grants permission to act.
    """
    report, _, by_judge, by_case = _scores(ballots)
    need(len(by_judge) >= 2 and len(by_case) >= 2,
         "Compare at least two cases with two independent reviewers.")
    qualified = [name for name, ok in report["eligible"].items() if ok]
    report.update(recommendation=None, margin=None)
    if len(qualified) < 2:
        return dict(report, reason="Fewer than two methods qualified. Retest with a viable comparison.")
    totals = {name: sum(row[name] for row in by_judge) for name in qualified}
    first, second = sorted(qualified, key=totals.get, reverse=True)[:2]
    gap = totals[first] - totals[second]
    report["margin"] = gap / (len(by_judge) * len(by_case))
    if gap == 0:
        return dict(report, reason="Eligible leaders tied. Try new briefs before choosing.")
    if any(row[first] <= row[other] for row in by_judge for other in qualified if other != first):
        return dict(report, reason="Reviewers split or tied on the leader. Compare fresh work.")
    return dict(report, recommendation=first,
                reason="Provisional lead with every reviewer. Confirm on fresh work before relying on it.")


def rank(ballots):
    """Replay the legacy control-preference rule. Use select() for new decisions."""
    report, trials, by_judge, by_case = _scores(ballots)
    recommendation, reason = _recommend(trials, by_judge, by_case)
    return dict(report, recommendation=recommendation, reason=reason)


def reviewed(folder, first, second):
    """Recover the reviewed briefs and both ballots without sharing the keys."""
    from .evidence import digest, read
    from .session import _load

    keys = _load(folder/"keys.json")
    need(len(keys) == 2, "Expected two ballots.")
    tasks, ballots = None, []
    for i, path in enumerate((first, second), 1):
        packet = read(folder/f"review-{i}.json")
        need(digest(packet) == keys[i-1]["digest"], "Review packet has changed.")
        need(tasks is None or tasks == packet["tasks"], "Mismatched reviewer briefs.")
        tasks = packet["tasks"]
        ballots.append((keys[i-1]["key"], read(path)))
    return tasks, ballots


def main(argv=None):
    """Split scorer packets from answer keys. Only the scorer packets are shared."""
    import argparse
    from pathlib import Path
    from .evidence import read, encode, digest
    from .runner import put
    from .session import _seal

    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="mode", required=True)
    create = sub.add_parser("prepare", help="Blind a completed comparison for two reviewers.")
    create.add_argument("input", type=Path)
    create.add_argument("folder", type=Path)
    result = sub.add_parser("score", help="Check two completed ballots and compare.")
    result.add_argument("folder", type=Path)
    result.add_argument("first", type=Path)
    result.add_argument("second", type=Path)
    result.add_argument("--legacy", action="store_true",
                        help="Replay the original control-preference rule for historical comparisons.")
    args = cli.parse_args(argv)
    folder = args.folder
    if args.mode == "prepare":
        data = read(args.input)
        need(isinstance(data, dict) and set(data) == {"tasks", "reviews", "submissions"}
             and isinstance(data["tasks"], dict) and len(data["tasks"]) >= 2
             and nonempty(data["reviews"]), "Supply tasks, review criteria and submissions.")
        packets, secrets = [], []
        for i in (1, 2):
            answers, key = blind(data["submissions"])
            need(answers.keys() == data["tasks"].keys(), "Supply work for all tasks.")
            packet = public_text(dict(tasks=data["tasks"], instructions=data["reviews"],
                                      answers=answers))
            packets.append(packet)
            secrets.append(dict(key=key, digest=digest(packet)))
        need(not folder.exists(), "Choose a fresh review directory.")
        folder.mkdir(mode=0o700, parents=True, exist_ok=False)
        _seal(folder/"keys.json", secrets)
        for i, packet in enumerate(packets, 1):
            put(folder/f"review-{i}.json", packet)
        print("Give each judge only their review file. Keep keys.json private.")
    else:
        _, ballots = reviewed(folder, args.first, args.second)
        print(encode(rank(ballots) if args.legacy else select(ballots)))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, Stop) as error:
        raise SystemExit(str(error)) from None
