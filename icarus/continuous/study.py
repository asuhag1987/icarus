"""Resumable private studies. One transaction per full simulated round."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3

from ..evidence import Stop, digest, need, read
from ..runner import locked, save, timestamp
from . import catalog, engine, feeds, reviews, scout

SAMPLE = Path(__file__).resolve().parents[2]/"references"/"continuous-sample.json"
NOTICE = "SIMULATION ONLY. Methods receive fictional effects. No evidence of real acquisition."


def _database(folder):
    db = sqlite3.connect(folder/"study.sqlite3", timeout=30)
    db.execute("CREATE TABLE IF NOT EXISTS runs (cycle INTEGER PRIMARY KEY, data TEXT, checksum TEXT)")
    return db


def _restore(db, cycle=None):
    row = (db.execute("SELECT data, checksum FROM runs ORDER BY cycle DESC LIMIT 1")
           if cycle is None else db.execute("SELECT data, checksum FROM runs WHERE cycle=?", (cycle,))).fetchone()
    if not row:
        return {}
    record = json.loads(row[0])
    need(digest(record) == row[1], "Study record changed. Restore the original file.")
    return record


def load(folder, cycle=None):
    need((folder/"study.sqlite3").is_file(), "Run a simulation first.")
    with closing(_database(folder)) as db:
        result = _restore(db, cycle)
    need(result, "No such cycle.")
    return result


def snapshot(cache, online=False, extras=(), previous=None):
    if not online:
        need(not extras, "Additional sources require an online refresh.")
        return read(SAMPLE), {}, []
    roots, revisions, unavailable = feeds.refresh(cache, extras)
    by_id = {}
    for name, root in sorted(roots.items()):
        try:
            rows = catalog.scan({name: root})
        except (Stop, OSError, ValueError):
            unavailable.append(name)
            revisions.pop(name)
            continue
        for row in rows:
            by_id.setdefault(row["id"], row)
    # Transient GitHub failure is not evidence of a withdrawal. Only reuse the
    # previously committed metadata for this exact source. Never attach new text.
    previous = previous or {}
    for name in unavailable:
        pin = previous.get("sources", {}).get(name)
        if pin:
            revisions[name] = pin
            prefix = f"https://github.com/{name}/blob/{pin}/"
            for row in previous["records"]:
                if row["url"].startswith(prefix):
                    by_id.setdefault(row["id"], row)
    need(by_id, "No usable source snapshot. Try again with a working public feed.")
    return list(by_id.values()), revisions, unavailable


def _scout(previous, cycle, revisions):
    if not revisions:
        return [], "Offline snapshot"
    queue = {r["repo"].lower(): r for r in previous if r["repo"].lower()
             not in {repo.lower() for repo in revisions}}
    try:
        found = scout.discover(cycle-1)
    except Stop:
        return list(queue.values()), "Search unavailable. Prior leads preserved."
    for row in found:
        key = row["repo"].lower()
        if key not in {repo.lower() for repo in revisions}:
            old = queue.pop(key, {})
            queue[key] = dict(row, tracks=sorted(set(row["tracks"] + old.get("tracks", []))))
    return list(queue.values())[-160:], "Searched "+scout.QUERIES[(cycle-1) % len(scout.QUERIES)][0]


def run(folder, seed, *, online=False, extras=(), rounds=1, batch=None):
    """A feed refresh serves all rounds in one run. Watch calls this again on each interval."""
    need(type(rounds) is int and 1 <= rounds <= 100, "Choose 1–100 rounds.")
    folder.mkdir(parents=True, mode=0o700, exist_ok=True)
    with locked(folder), closing(_database(folder)) as db:
        previous = _restore(db)
        if previous:
            need(previous["state"]["seed"] == seed and bool(previous["sources"]) == online,
                 "Use the original seed and source mode or start another study.")
        feedback = reviews.merge(previous.get("feedback", {}), batch)
        records, revisions, unavailable = snapshot(folder/"feeds", online, extras, previous)
        for _ in range(rounds):
            state, report, ledger = engine.advance(previous.get("state", {}), records, seed, feedback)
            leads, status = _scout(previous.get("leads", []), state["cycle"], revisions)
            record = dict(notice=NOTICE, created=timestamp(), sources=revisions, records=records,
                          refresh_failures=unavailable,
                          leads=leads, search=status, feedback=feedback, state=state, report=report, ledger=ledger)
            with db:
                db.execute("INSERT INTO runs VALUES (?, ?, ?)",
                           (state["cycle"], json.dumps(record, allow_nan=False), digest(record)))
            previous = record
            save(folder/"latest.md", render(record))
        return record


def render(record):
    report = record["report"]
    names = {r["id"]: r["name"] for r in record["records"]}
    names["plain"] = "Brief only"
    names[None] = "Hold for review"
    lines = ["# Simulated acquisition • round "+str(report["cycle"]), "", NOTICE, "",
             f'{report["documents"]} distinct documents. {report["added"]} added, {report["withdrawn"]} withdrawn.',
             f'{record["search"]}. {len(record["leads"])} project leads awaiting source review.', "",
             "Results cover cohorts that matured this round. Validation populations are separate. "
             "Each row varies one assignment while holding the rest of a fictional campaign fixed.", "",
             "| Assignment | Exposures | Starts | Paid | Retained | Pending batches | Blind review leader | Simulation pick |",
             "| --- | ---: | ---: | ---: | ---: | ---: | --- | --- |"]
    if record.get("refresh_failures"):
        lines[4:4] = ["Refresh unavailable for " + ", ".join(record["refresh_failures"])
                      + ". Prior indexed versions retained where available.", ""]
    for track, row in report["tracks"].items():
        review = row.get("draft_screen")
        leader = "Unreviewed"
        if review:
            if review["preferred"]:
                leader = names.get(review["preferred"], "Version unavailable")
            else:
                leader = "Brief only" if review["unaided_won"] else "No clear winner"
        c = row["matured"]
        lines.append(f'| {track} | {c["exposures"]} | {c["starts"]} | {c["paid"]} | '
                     f'{c["retained"]} | {row["pending"]} | {leader} | {names[row["confirmed"]]} |')
    lines.extend(["", "The next simulation can revisit any candidate. A synthetic result never changes a live assignment."])
    return "\n".join(lines)
