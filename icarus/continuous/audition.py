"""Pair private drafts with and without one explicitly reviewed reading."""
from datetime import date
from hashlib import sha256
import re

from .. import learning, methods, work
from ..evidence import digest, need, nonempty, public_text
from ..runner import timestamp
from ..session import Pending
from ..workforce import checked
from . import catalog


# creator_review is the writer for creator terms. It does not judge other drafts.
_STAGES = {track: track + "_specialist" for track in methods.ROLES}
_STAGES.update(reddit="community_reddit", discord="community_discord",
               social="social_draft", creators="creator_review", paid="paid_campaign")


def _reading(track, record, roots, approved):
    need(track in learning.menu() and isinstance(record, dict)
         and isinstance(record.get("tracks"), list) and track in record["tracks"]
         and nonempty(approved) and re.fullmatch("[0-9a-f]{64}", approved)
         and approved == record.get("id"), "Approve the exact reading for this assignment.")
    text = catalog.text_for(record, roots)
    need(sha256(text.encode()).hexdigest() == approved, "Reading changed.")
    return public_text(text)


def _reader(ask, track, text):
    """Decorate only the chosen writer. Other specialists and reviewers keep their own requests."""
    def request(stage, instructions, payload, schema):
        if stage == _STAGES[track]:
            need("method_documents" not in payload, "Use a writer with no other reading.")
            instructions += "\n" + methods.GUIDANCE
            payload = public_text(dict(payload, method_documents=[text]))
        return ask(stage=stage, instructions=instructions, payload=payload, schema=schema)
    return request


def guided(ask, track, record, roots, approved):
    """Wrap a private host exchange for a separately authorized, delegated rehearsal."""
    need(track in _STAGES, "Use the checked handoff for a deterministic operator.")
    return _reader(ask, track, _reading(track, record, roots, approved))


def packets(track, record, roots, approved, spec, *, as_of=None, replies=None):
    """Return independent host requests or checked outputs. Replay with cumulative replies.

    Supply the same original inputs, date and a list of {binding, output} objects on
    each round. Reviewers receive their own requests, never this entire private bundle.
    """
    text = _reading(track, record, roots, approved)
    when = timestamp()[:10] if as_of is None else as_of
    need(nonempty(when), "Use an ISO date.")
    date.fromisoformat(when[:10])
    prepared = work.prepare(spec)  # apply exclusions across the full original brief
    jobs = [job for job in prepared["jobs"] if
            (job["data"].get("platform") if job["operator"] == "community"
             else job["operator"]) == track]
    need(jobs and not any(job["after"] for job in jobs), "Supply independent jobs for this assignment.")
    for job in jobs:
        if track in _STAGES:
            job["writer"] = "standard" if job["operator"] == "community" else "generalist"
    selected = dict(prepared, jobs=jobs)
    context = digest([track, approved, selected, when])
    given = {}
    need(replies is None or isinstance(replies, list), "Supply a list of host replies.")
    for row in replies or []:
        need(isinstance(row, dict) and set(row) == {"binding", "output"}
             and nonempty(row["binding"]) and row["binding"] not in given,
             "Use each request binding once.")
        given[row["binding"]] = row["output"]
    used = set()

    def run(arm):
        requested, seen = {}, set()

        def ask(**task):
            binding = digest([context, arm, task])
            seen.add(binding)
            if binding in given:
                used.add(binding)
                return checked(given[binding], task["schema"])
            requested[binding] = public_text(dict(task, binding=binding))
            raise Pending()

        worker = ask if arm == "plain" else _reader(ask, track, text)
        results = work.run_jobs(selected, when, worker)
        return dict(requests=list(requested.values()), results=results), bool(seen)

    report = dict(track=track, as_of=when, reading=approved)
    plain, asked = run("plain")
    if asked:
        report["plain"] = plain
        report["guided"], _ = run("guided")
    else:
        # This includes factual checks, blocked placements and the paid mix calculator.
        report["checked"] = plain["results"]
        if any(not row["challenge"] for row in plain["results"]):
            report["reference"] = text
    need(used == given.keys(), "Unknown or stale rehearsal reply.")
    return report
