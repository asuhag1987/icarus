"""Offline, out-of-sample tests of how a specialist chooses a method."""
import argparse
from hashlib import sha256
from pathlib import Path
from statistics import mean

from . import contest
from .evidence import Stop, digest, encode, need, nonempty, public_text, read
from .operators import TEAM
from .session import _load, _seal


TRACKS = set(TEAM) | {"reddit", "discord"}
PLAIN = "generalist"


def menu():
    """Return source links and digests only. No reference enters a default job."""
    return read(Path(__file__).resolve().parents[1] / "references" / "reading.json")


def reference(track, checkout):
    """Read one passive text file on request, without running or fetching anything."""
    record = menu().get(track)
    need(record is not None, "Choose an assignment in the reading menu.")
    root = Path(checkout).resolve()
    relative = record["url"].split("/blob/", 1)[1].split("/", 1)[1]
    path = (root / relative).resolve()
    need(path.is_relative_to(root) and path.is_file() and path.stat().st_size <= 100_000,
         "Use a local checkout of the listed source.")
    data = path.read_bytes()
    need(sha256(data).hexdigest() == record["sha256"],
         "The reference changed. Review it separately as a new candidate.")
    return public_text(data.decode("utf-8"))


def _trial(row):
    need(isinstance(row, dict) and set(row) == {"versions", "cases", "ballots"},
         "Supply method versions, case content and blinded ballots.")
    cases, versions = row["cases"], row["versions"]
    report = contest.select(row["ballots"])
    need(isinstance(versions, dict) and versions.keys() == report["means"].keys()
         and all(nonempty(v) for v in versions.values()),
         "Bind all methods to their tested versions.")
    need(isinstance(cases, dict) and cases.keys() == report["per_case"].keys()
         and all(cases.values()), "Identify the brief behind every graded case.")
    hashes = sorted(digest(value) for value in cases.values())
    need(len(set(hashes)) == len(hashes), "Repeated case content.")
    return hashes, report


def _roster(batch):
    need(isinstance(batch, dict) and set(batch) == {"model", "trials"}
         and nonempty(batch["model"]) and isinstance(batch["trials"], dict)
         and batch["trials"] and batch["trials"].keys() <= TRACKS,
         "Use one model profile and registered assignments.")
    return batch["trials"]


def freeze(batch):
    """Record a hypothesis before opening new results. No fallback to an unsafe draft."""
    plans = {}
    for track, row in _roster(batch).items():
        hashes, report = _trial(row)
        leader = report["recommendation"]
        choice = leader or (PLAIN if report["eligible"][PLAIN] else None)
        plans[track] = dict(versions=row["versions"].copy(), cases=hashes,
                            leader=leader, trial=choice)
    return public_text(dict(model=batch["model"], plans=plans))


def _original(ballots, names):
    """Measure repeatability separately from the arrival of new alternatives."""
    pairs = []
    for key, grades in ballots:
        kept = {c: {k: n for k, n in labels.items() if n in names}
                for c, labels in key.items()}
        pairs.append((kept, {c: {k: grades[c][k] for k in labels}
                             for c, labels in kept.items()}))
    return contest.select(pairs)


def replay(plan, batch):
    """Compare frozen picks with fixed alternatives. Keep all failures in the sample."""
    trials = _roster(batch)
    need(batch["model"] == plan["model"] and trials.keys() == plan["plans"].keys(),
         "Repeat the same model profile and assignments.")
    results = {}
    for track, row in trials.items():
        old = plan["plans"][track]
        hashes, report = _trial(row)
        need(not set(hashes).intersection(old["cases"]), "Use fresh confirmation briefs.")
        need(old["versions"].items() <= row["versions"].items(),
             "Restore the original versions. Give new methods distinct names.")
        original = _original(row["ballots"], old["versions"])
        choice = old["trial"]
        leader = report["recommendation"]
        # A fallback is never a first-round victory. One surprising result is a new trial.
        repeat = leader if leader == old["leader"] == original["recommendation"] else None
        results[track] = dict(frozen=choice, initial_leader=old["leader"],
                              original_field_leader=original["recommendation"],
                              fresh_leader=leader, repeated=repeat,
                              next_trial=leader or (PLAIN if report["eligible"][PLAIN] else None),
                              means=report["means"], eligible=report["eligible"],
                              reason=report["reason"])

    # Equal weight per assignment, including separate community placements.
    # Never silently discard holds or methods missing from part of the comparison.
    def summary(pairs):
        scores = [r["means"][name] for r, name in pairs if name is not None]
        return dict(assigned=len(scores), total=len(pairs),
                    qualified=sum(r["eligible"].get(name, False) for r, name in pairs),
                    mean=round(mean(scores), 2) if len(scores) == len(pairs) else None)

    fixed = set.intersection(*(set(r["means"]) for r in results.values()))
    return dict(tracks=results, frozen=summary([(r, r["frozen"]) for r in results.values()]),
                fixed={name: summary([(r, name) for r in results.values()]) for name in sorted(fixed)})


def read_batch(path):
    """Also accept existing contest folders with first.json and second.json grades."""
    batch = read(path)
    base = path.parent.resolve()
    for track, row in _roster(batch).items():
        if isinstance(row, dict) and set(row) == {"versions", "folder"}:
            need(nonempty(row["folder"]), "Identify the completed review folder.")
            folder = (base / row["folder"]).resolve()
            need(folder.is_relative_to(base), "Use a review folder under the batch directory.")
            cases, ballots = contest.reviewed(folder, folder/"first.json", folder/"second.json")
            batch["trials"][track] = dict(versions=row["versions"], cases=cases, ballots=ballots)
    return batch


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="phase", required=True)
    sub.add_parser("menu")
    guide = sub.add_parser("reference")
    guide.add_argument("track")
    guide.add_argument("checkout", type=Path)
    for phase in ("freeze", "replay"):
        command = sub.add_parser(phase)
        command.add_argument("batch", type=Path)
        command.add_argument("plan", type=Path)
    args = parser.parse_args()
    try:
        if args.phase == "menu":
            print(encode(menu()))
            return
        if args.phase == "reference":
            print(reference(args.track, args.checkout))
            return
        batch = read_batch(args.batch)
        if args.phase == "freeze":
            plan = freeze(batch)
            need(not args.plan.exists(), "Use a fresh plan path.")
            _seal(args.plan, plan)
        else:
            print(encode(replay(_load(args.plan), batch)))
    except Stop as exc:
        raise SystemExit(str(exc)) from None
    except (OSError, ValueError, LookupError, TypeError, RecursionError):
        raise SystemExit("Check batch, plan and file paths.") from None


if __name__ == "__main__":
    main()
