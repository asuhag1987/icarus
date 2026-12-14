"""Prepare evidence offline. No accounts, model calls, sending or spending."""
import argparse

from . import GROUPS, build
from ..evidence import Stop, need, read


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("group", choices=GROUPS, nargs="?")
    parser.add_argument("input", nargs="?", help="Private JSON in the corresponding demo format")
    parser.add_argument("--demo", action="store_true", help="Run one or all groups with fictional evidence")
    parser.add_argument("--capture", action="append", default=[], help="Append a reviewed search or visibility JSON")
    args = parser.parse_args(argv)
    try:
        need((args.demo and not args.input and not args.capture)
             or (not args.demo and args.group and args.input), "Choose --demo or a group and input file.")
        need(len(args.capture) <= 50, "Supply up to fifty reviewed captures.")
        for group in ([args.group] if args.group else GROUPS):
            folder, roles = build(group, None if args.demo else _object(args.input),
                                  captures=[_object(p) for p in args.capture])
            print(folder/"report.json")
            if roles:
                print(folder/"brief.json", " | ", ", ".join(roles))
            else:
                print("Held. See report for missing evidence.")
    except Stop as exc:
        raise SystemExit(str(exc)) from None
    except (OSError, ValueError, TypeError, LookupError, AttributeError, OverflowError, RecursionError):
        raise SystemExit("Check file paths, input format and limits against the demo.") from None


def _object(path):
    data = read(path)
    need(isinstance(data,dict), "Supply a JSON object.")
    return data


if __name__ == "__main__":
    main()
