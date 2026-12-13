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
    files = [root / "private" / name for name in ("mission.json", "ICARUS-CONTEXT.md", "launch.json", "growth.json", "product.json")]
    notes = [p.read_text(encoding="utf-8") if p.exists() else None for p in files]
    if display:
        print(principles, flush=True)
        if private and not any(key in os.environ for key in ("CI", "GITHUB_ACTIONS")):
            for note in public_text(notes):
                if note:
                    print(note, flush=True)
    return digest([principles, *notes])


def acquisition_check(root, *, required=False):
    """A private prelaunch checkout must show what could bring in a new user."""
    from icarus.evidence import read
    from icarus.session import Session
    from icarus.acquisition import verified
    brief = root / "private" / "mission.json"
    if not brief.exists():
        return
    try:
        profile=read(brief)
        if not isinstance(profile,dict):
            raise ValueError
    except ValueError:
        need(not required, "Invalid private mandate.")
        print("Cannot check acquisition until the mandate is valid.")
        return
    if profile.get("phase")!="prelaunch":
        return
    failure="Acquisition unproven. Require a reviewed route, audience-facing work and a path to try."
    pointer=brief.parent / "teams" / "current.json"
    if pointer.is_file():
        s=Session(root,read(pointer)["id"])
        setup=s.current()["setup"]
        if "strategy" in setup.get("adaptive",{}):
            from icarus.lead import verify_run
            from icarus.session import _load
            if setup["adaptive"].get("operate"):
                current=s.folder/"lead.json"
                if current.is_file() and _load(current)["status"] in (
                        "Founder decision","Awaiting receipt","Stopped","Decision limit"):
                    checked=verify_run(s)
                    if any(e.get("review",{}).get("approved") and e["move"]["action"]=="attempt"
                           for e in checked["work"]["history"]):
                        print("Current team replayed through independently reviewed work. No demand inferred.")
                        return
                need(not required,"Current team has no verified operation. An earlier exercise cannot qualify it.")
                print("Current team is still preparing a reviewed operation.")
                return
            if (s.folder/"lead.json").is_file() and _load(s.folder/"lead.json")["status"]=="Reviewed plan":
                verify_run(s)
                print("Launch plan replayed. This does not establish acquisition.")
            previous=pointer.with_name("rehearsal.json")
            if not previous.is_file():
                need(not required,failure)
                print(failure)
                return
            s=Session(root,read(previous)["id"])
            setup=s.current()["setup"]
        if "adaptive" in setup and setup["profile"]==profile and (s.folder/"lead.json").is_file():
            from icarus.lead import latest_attempt, verify_run
            from icarus.session import _load
            if _load(s.folder/"lead.json")["status"] in ("Stopped","Decision limit"):
                state=verify_run(s)
                if latest_attempt(state):
                    print("Acquisition rehearsal verified. Private decisions replayed. No market results inferred.")
                    return
        if s.record.is_file() and setup["profile"]==read(brief):
            s.check_skills(setup)
            state=s.read()
            if verified(state) and state["goal"]==setup["profile"]["decision_context"]:
                item=next(j for j in state["jobs"] if j["id"]==state["acquisition"]["job"])
                asset=s.folder/(item["id"]+".txt")
                if asset.is_file() and asset.read_text(encoding="utf-8")==item["output"]["asset"]+"\n":
                    print("Acquisition rehearsal verified. No market results inferred.")
                    return
                failure="The reviewed invitation is missing or changed. Rebuild the team report."
    need(not required,failure)
    print(failure)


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
            acquisition_check(root)
            print("Checkpoint started. Which capability will the test demonstrate?")
            return
        need(marker.is_file(), "Run check.py start before reviewing a build.")
        need(marker.read_text().strip() == current, stale)
        if args.stage == "review":
            acquisition_check(root)
            print("Mandate unchanged. Does this change advance the chosen capability?")
            return
        acquisition_check(root, required=True)
        for command in (["-m", "unittest", "discover", "-s", "tests"], ["crew.py", "drill"]):
            subprocess.run([sys.executable, *command], cwd=root, check=True)
            need(snapshot(root) == current, stale)
        acquisition_check(root, required=True)
        print("Mandate unchanged. Tests and offline drill passed.")


if __name__ == "__main__":
    try:
        main()
    except Stop as exc:
        sys.exit(str(exc))
    except (OSError, UnicodeError, subprocess.CalledProcessError):
        sys.exit("Build check failed. Inspect the preceding output and retry.")
