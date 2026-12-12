"""One assignment, immutable run folders and a guarded current pointer."""
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import os
from pathlib import Path
import re
import tempfile
import time
import uuid

from . import VERSION
from .brief import DISCOVERY, METHODS, instructions
from .evidence import Stop, digest, encode, load_case, need, packet, read, public_text
from .model import DECISION_SCHEMA, Live, check_decision, official_client


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def save(path, text):
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False, encoding="utf-8") as tmp:
        try:
            tmp.write(text + "\n")
            tmp.flush()
            os.fsync(tmp.fileno())
        except Exception:
            os.unlink(tmp.name)
            raise
    os.replace(tmp.name, path)


def put(path, obj):
    save(path, encode(obj))


@contextmanager
def locked(folder):
    with (folder / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def brief(answer, case, meta):
    def plain(value):
        return " ".join(value.split()).replace("<", "&lt;").replace(">", "&gt;").replace("[", "\\[")
    lines = ["# Icarus · Decision brief", "",
             f"**Draft · {meta['mode']} · {meta['started'][:10]}**", "",
             plain(answer["decision"])]
    if meta["mode"] == "Recorded example":
        lines[3:3] = ["This fictional example replays a saved answer without calling a model.", ""]
    for key, label in (("basis", "What supports it"), ("alternative", "Strongest alternative"),
                       ("next_test", "Smallest useful test"), ("creative", "Creative example"),
                       ("cash", "Cash needed"), ("founder_time", "Founder time"),
                       ("uncertainty", "What is unknown"), ("reverse_if", "What changes the decision"),
                       ("review", "When to review")):
        if answer[key].strip():
            lines.extend(["", f"**{label}** — {plain(answer[key])}"])
    sources = case.get("sources", [])
    if sources:
        lines.extend(["", "## Evidence", ""])
        for s in sources:
            if s["id"] in answer["source_ids"]:
                lines.append(f"- {plain(s['id'])} · {plain(s['claim'])} [Source](<{s['url']}>)")
    lines += ["", "No action authorized. Check current facts and permissions before using this draft.",
              "", "Input revision " + meta["revision"][:12] + " · Run " + meta["run"]]
    return "\n".join(lines)


def load_profile(path):
    if not path:
        return {"public_question": DISCOVERY}
    profile = public_text(read(path))
    need(isinstance(profile, dict) and set(profile) <= {"public_question", "decision_context"}
         and isinstance(profile.get("public_question"), str) and profile["public_question"].strip()
         and isinstance(profile.get("decision_context", ""), str),
         "Supply a public_question and optionally decision_context in the profile.")
    return profile


def run(args, client_factory=official_client):
    start = time.monotonic()
    live = args.live
    discovery = args.command == "discover"
    demo = args.command == "demo"
    need(not args.profile or discovery, "Use --profile only for discovery.")
    profile = load_profile(args.profile) if discovery else None
    need(not (args.answer and live), "Choose live or imported results, never both.")
    need(live or not args.allow_calls, "A call allowance requires --live.")
    need(not discovery or live, "Discovery needs --live --allow-calls 2. Try demo for offline use.")
    need(not demo or not (live or args.answer), "Demo is permanently offline.")
    need(args.command == "decide" or not args.case, "--case is only for decide.")
    if demo:
        samples = Path(__file__).resolve().parent.parent / "examples"
        args.file, args.answer = samples / "evidence.json", samples / "answer.json"
    mode = ("Recorded example" if demo else "Live research" if discovery else
            "Model on supplied evidence" if live else "Imported answer" if args.answer else "Prepared only")
    job = args.job or ("discovery" if discovery else "demo" if demo else None)
    case = None if discovery else load_case(args.file, args.case)
    if not job:
        job = case.get("replaces") or case["id"]
    need(isinstance(job, str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,69}", job),
         "Set --job to a simple identifier.")
    methods = [] if args.methods == "none" else list(dict.fromkeys(args.methods.split(",")))
    need(all(m in METHODS for m in methods), "Methods are creative, investment or none.")
    need(1 <= args.timeout <= 600 and 1 <= args.searches <= 12 and 512 <= args.output_tokens <= 8000,
         "Limits out of range. Check --help.")
    need(re.fullmatch(r"[a-zA-Z0-9_.:-]{1,120}", args.model), "Invalid model name.")
    public_text({"model": args.model, "job": job})
    meta = {"run": uuid.uuid4().hex, "started": timestamp(), "mode": mode,
            "version": VERSION, "job": job, "state": "pending", "calls": [],
            "model": args.model if live else None, "methods": {m: METHODS[m][0] for m in methods},
            "limits": {"calls": args.allow_calls, "output_tokens_per_call": args.output_tokens,
                       "seconds": args.timeout, "searches": args.searches if discovery else 0}}
    provider = Live(args, meta["calls"], client_factory) if live else None
    # Preview and demonstration runs cannot displace a working recommendation.
    bucket = "samples" if demo else "previews" if not live and not args.answer else "decisions"
    parent = Path(args.out) / bucket / job
    folder = parent / meta["run"]
    folder.mkdir(parents=True, mode=0o700)
    latest = parent / "latest.json"
    with locked(parent):
        put(latest, {"run": meta["run"], "state": "pending"})
    try:
        if discovery:
            case = provider.discover(meta["started"], profile["public_question"])
            if profile.get("decision_context"):
                case["common_brief"] = profile["decision_context"]
        meta["revision"] = digest(case)
        put(folder / "evidence.json", case)
        request = {"instructions": instructions(methods), "input": packet(case)}
        meta["prompt_hash"] = digest(request)
        put(folder / "request.json", {**request, "output_schema": DECISION_SCHEMA})
        answer = None
        if live:
            answer, _ = provider.ask(request["instructions"], request["input"])
        elif args.answer:
            imported = public_text(read(args.answer))
            need(imported.get("revision") == meta["revision"], "Answer belongs to a different input revision.")
            answer = imported["answer"]
        if answer is not None:
            check_decision(answer, case)
            put(folder / "answer.json", {"revision": meta["revision"], "answer": answer})
        meta["state"] = "draft" if answer is not None else "prepared"
    except Stop as exc:
        meta.update(state="failed", error=str(exc))
    except Exception:
        meta.update(state="failed", error="Invalid input, malformed response or file error.")
    finally:
        with locked(parent):
            owns_slot = read(latest)["run"] == meta["run"]
            if meta["state"] in ("draft", "prepared"):
                try:
                    fresh = (profile == load_profile(args.profile) if discovery else
                             digest(load_case(args.file, args.case)) == meta["revision"])
                except Exception:
                    fresh = False
                if not owns_slot or not fresh:
                    meta["state"] = "superseded"
                elif meta["state"] == "draft":
                    save(folder / "decision.md", brief(answer, case, meta))
            meta["elapsed_seconds"] = round(time.monotonic() - start, 3)
            put(folder / "run.json", meta)
            if owns_slot:
                put(latest, {"run": meta["run"], "state": meta["state"],
                             "revision": meta.get("revision"), "draft": (
                                 meta["run"] + "/decision.md" if meta["state"] == "draft" else None)})
    return folder, meta
