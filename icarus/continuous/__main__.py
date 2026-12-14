"""Continuously discover methods. Only simulate their acquisition outcomes."""
import argparse
from pathlib import Path
import re
import sqlite3
import sys
from tempfile import mkdtemp
import time

from ..evidence import Stop, encode, need, read
from ..learning import menu, read_batch
from ..runner import put
from . import audition, benchmark, catalog, study


def _show(args, record):
    track = args.track
    if track is None:
        print(study.render(record))
        return
    row = record["report"]["tracks"][track]
    candidates = catalog.ranked(record["records"], track)
    active = [r for r in candidates if r["id"] in row["methods"]]
    queue = [r for r in record["leads"] if track in r["tracks"]]
    print(encode(dict(notice=study.NOTICE, track=track, results=row, active=active,
                      candidates=candidates, leads=queue, search=record["search"])))


def _packet(args, folder, record):
    need(record["sources"], "Use a study with locally cached Git snapshots.")
    verdict = study.load(folder).get("feedback", {}).get(args.track, {})
    need(args.approved not in verdict.get("excluded", []), "The latest review excluded this reading.")
    candidates = [r for r in record["records"] if args.track in r["tracks"]]
    source = next((r for r in candidates if r["id"] == args.approved), None)
    roots = {name: folder/"feeds"/name for name in record["sources"]}
    answers = read(args.replies) if args.replies else None
    output = audition.packets(args.track, source, roots, args.approved, read(args.spec),
                              as_of=args.as_of, replies=answers)
    path = Path(mkdtemp(dir=folder, prefix="audition-"))/"requests.json"
    put(path, output)
    print(path)


def _run(folder, args):
    return study.run(folder, args.seed, online=args.online, extras=args.source, rounds=args.rounds,
                     batch=read_batch(args.reviews) if args.reviews else None)


def watch(folder, args):
    need(args.interval >= 60, "Use an interval of at least one minute.")
    while True:
        try:
            record = _run(folder, args)
            print(record["created"], "Simulated round", record["report"]["cycle"],
                  record["search"], folder/"latest.md", flush=True)
        except Stop as error:
            print(error, file=sys.stderr, flush=True)
        time.sleep(args.interval)


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--study", default="rehearsal", help="Independent private study name")
    sub = cli.add_subparsers(dest="command", required=True)
    for command in ("run", "watch"):
        run = sub.add_parser(command)
        run.add_argument("--online", action="store_true", help="Refresh public GitHub sources")
        run.add_argument("--reviews", type=Path, help="Completed private blind-review batch")
        run.add_argument("--seed", type=int, default=17)
        run.add_argument("--source", action="append", default=[], help="Extra approved GitHub owner/repo")
        run.set_defaults(rounds=1)
        if command == "watch":
            run.add_argument("--interval", type=int, default=86400, help="Seconds between refreshes")
        else:
            run.add_argument("--rounds", type=int, default=1)
    tasks = sorted(menu())
    show = sub.add_parser("show")
    show.add_argument("track", nargs="?", choices=tasks)
    show.add_argument("--cycle", type=int)
    evaluate = sub.add_parser("benchmark")
    evaluate.add_argument("--seeds", type=int, default=16)
    packet = sub.add_parser("audition")
    packet.add_argument("track", choices=tasks)
    packet.add_argument("spec", type=Path)
    packet.add_argument("--approved", required=True, help="Content SHA-256 of the reviewed reference")
    packet.add_argument("--cycle", type=int)
    packet.add_argument("--as-of")
    packet.add_argument("--replies", type=Path)
    args = cli.parse_args(argv)
    try:
        need(re.fullmatch("[a-zA-Z0-9][a-zA-Z0-9_-]{0,60}", args.study), "Choose a short study name.")
        folder = Path("private")/"continuous"/args.study
        if args.command == "benchmark":
            print(encode(benchmark.compare(read(study.SAMPLE), args.seeds)))
        elif args.command == "run":
            record = _run(folder, args)
            print(study.render(record))
            print(folder/"latest.md")
        elif args.command == "watch":
            watch(folder, args)
        elif args.command == "show":
            _show(args, study.load(folder, args.cycle))
        elif args.command == "audition":
            _packet(args, folder, study.load(folder, args.cycle))
    except Stop as exc:
        raise SystemExit(str(exc)) from None
    except (OSError, sqlite3.Error, KeyError, TypeError, ValueError, RecursionError):
        raise SystemExit("Check the private study files, repository cache and input format.") from None
    except KeyboardInterrupt:
        print("Stopped. Completed rounds are saved.")


if __name__ == "__main__":
    main()
