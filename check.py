"""Recheck the current engineering mandate and exercise the offline build."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

from icarus.evidence import Stop, digest, need, public_text
from icarus.runner import locked, save

ROOT = Path(__file__).resolve().parent


def snapshot(root, display=False, private=False):
    principles = (root / "AGENTS.md").read_text(encoding="utf-8")
    need(principles.strip(), "Missing build instructions.")
    files = [root / "private" / name for name in ("mission.json", "ICARUS-CONTEXT.md")]
    notes = [p.read_text(encoding="utf-8") if p.exists() else None for p in files]
    if display:
        print(principles, flush=True)
        if private and not any(key in os.environ for key in ("CI", "GITHUB_ACTIONS")):
            for note in public_text(notes):
                if note:
                    print(note, flush=True)
    return digest([principles, *notes])


def main(argv=None, root=ROOT):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("start", "review", "finish"))
    parser.add_argument("--show", action="store_true", help="Display the private brief locally.")
    args = parser.parse_args(argv)
    folder = root / "runs" / "checks"
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    marker = folder / "mandate"
    stale = "Mandate changed. Reconcile the work and run check.py start again."
    with locked(folder):
        current = snapshot(root, display=True, private=args.show)
        if args.stage == "start":
            save(marker, current)
            print("Checkpoint started. Which capability will the test demonstrate?")
            return
        need(marker.is_file(), "Run check.py start before reviewing a build.")
        need(marker.read_text().strip() == current, stale)
        if args.stage == "review":
            print("Mandate unchanged. Does this change advance the chosen capability?")
            return
        for command in (["-m", "unittest", "discover", "-s", "tests"], ["crew.py", "drill"]):
            subprocess.run([sys.executable, *command], cwd=root, check=True)
            need(snapshot(root) == current, stale)
        print("Mandate unchanged. Tests and offline drill passed.")


if __name__ == "__main__":
    try:
        main()
    except Stop as exc:
        sys.exit(str(exc))
    except (OSError, UnicodeError, subprocess.CalledProcessError):
        sys.exit("Build check failed. Inspect the preceding output and retry.")
