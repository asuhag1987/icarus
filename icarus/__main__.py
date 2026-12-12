"""Run with python3 -m icarus from the project root."""
import argparse
import sys
from .evidence import Stop
from .runner import run


def parse(argv=None):
    p = argparse.ArgumentParser(description="Icarus · one research decision. Local, no action.")
    p.add_argument("command", choices=["demo", "discover", "decide"])
    p.add_argument("file", nargs="?", help="Evidence JSON, only for decide.")
    p.add_argument("--profile", help="Discovery JSON with public_question and optional decision_context.")
    p.add_argument("--case", help="Select one ID in a case collection.")
    p.add_argument("--job", help="Stable ID across revisions of one decision.")
    p.add_argument("--out", default="runs", help="Private local run directory.")
    p.add_argument("--methods", default="investment,creative", help="creative, investment, both comma-separated or none")
    p.add_argument("--model", default="gpt-6.3-astra")
    p.add_argument("--answer", help="Offline revision-bound JSON answer for decide.")
    p.add_argument("--live", action="store_true", help="Opt in to metered OpenAI API access.")
    p.add_argument("--allow-calls", type=int, default=0, help="2 for discover, 1 for live decide")
    p.add_argument("--timeout", type=int, default=120, help="Time budget in seconds, 1 to 600")
    p.add_argument("--output-tokens", type=int, default=3000, help="Per-call limit, 512 to 8000")
    p.add_argument("--searches", type=int, default=5, help="Discovery tool limit, 1 to 12")
    args = p.parse_args(argv)
    if (args.command == "decide") != bool(args.file):
        p.error("Only decide needs a file.")
    return args


def main(argv=None):
    try:
        folder, meta = run(parse(argv))
        print(meta["state"].upper(), folder)
        if meta["state"] == "draft":
            print((folder / "decision.md").read_text(encoding="utf-8"))
        elif meta["state"] == "prepared":
            print("Offline preview. No model call. See request.json and run.json.")
        else:
            print(meta.get("error", "A newer input superseded this run."), file=sys.stderr)
            return 1
        return 0
    except Stop as exc:
        print(str(exc), file=sys.stderr)
    except Exception:
        print("Cannot read input or start the run. Check the file and settings.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
