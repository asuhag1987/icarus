"""Single approved email from a current, verified crew run. No automatic retry."""
from datetime import timedelta
import os
from pathlib import Path
import re

from .delivery import build_message, deliver
from .evidence import digest, need, nonempty, public_text, read, validate_sources
from .outcomes import _time
from .runner import locked, put, timestamp

RESULTS = ("interested", "declined", "paid-only", "no-reply", "question-only",
           "bounced", "unavailable", "placed")
_WEEK = timedelta(days=7)
_MAIL = re.compile(r"To: (\S+)\nSubject: ([^\n]+)\n\n(.+)", re.S)


def _preview(state, job_id, sender, route):
    need(state.get("phase", "operating") == "operating", "Prelaunch runs cannot send or reserve.")
    need(route in ("host", "smtp"), "Choose a single delivery route.")
    need(state.get("mode") in ("ChatGPT", "API") and not state.get("stale"),
         "Only current, unsimulated work can be submitted.")
    age = _time(timestamp()) - _time(state.get("created"))
    need(timedelta(0) <= age < _WEEK, "Review this opportunity again before submitting.")
    matches = [j for j in state["jobs"] if j.get("id") == job_id]
    need(len(matches) == 1, "Expected one job.")
    job = matches[0]
    need(job.get("status") == "Prepared" and (job.get("review") or {}).get("verdict") == "pass"
         and type(job.get("cash")) in (int, float) and job["cash"] == 0,
         "Only reviewed, zero-cost assets are eligible.")
    asset = (job.get("output") or {}).get("asset")
    match = nonempty(asset) and "\r" not in asset and _MAIL.fullmatch(asset)
    need(match, "Expected a plain email with To, Subject, blank line and body.")
    recipient, subject, body = match.groups()
    run = state["id"]
    build_message(sender, recipient, subject, body, f"{run}.{job_id}")
    sources = state["sources"]
    refs = job.get("source_ids")
    need(isinstance(refs, list) and set(refs) <= validate_sources(sources), "Check source IDs.")
    exact = r"(?<![\w.+@-])" + re.escape(recipient) + r"(?![\w+@-]|\.[\w-])"
    need(any(s["id"] in refs and re.search(exact, s["claim"], re.I) for s in sources),
         "Recipient is missing from the cited evidence.")
    preview = dict(run=run, job=job_id, route=route, sender=sender, recipient=recipient,
                   subject=subject, body=body)
    return dict(preview, confirmation=digest([state, preview])[:16])


class Dispatch:
    """The caller checks current run integrity and obtains permission for the exact action."""

    def __init__(self, root):
        self.folder = Path(root) / "private"
        self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.path = self.folder / "dispatch.json"

    def _read(self):
        if not self.path.exists():
            return {}
        data = read(self.path)
        need(isinstance(data, dict) and isinstance(data.get("records"), dict)
             and data.get("digest") == digest(data["records"]), "Reconcile the private dispatch log.")
        return data["records"]

    def _store(self, records):
        put(self.path, dict(records=records, digest=digest(records)))

    def get(self, run_id, job_id):
        with locked(self.folder):
            return self._read().get(digest([run_id, job_id]), {})

    def _prepare(self, records, state, job_id, sender, route):
        preview = _preview(state, job_id, sender, route)
        need(digest([state["id"], job_id]) not in records
             and not any(r["recipient"].casefold() == preview["recipient"].casefold()
                         for r in records.values()),
             "A prior attempt exists. Reconcile the account before proceeding.")
        return preview

    def preview(self, state, job_id, sender, route):
        with locked(self.folder):
            return self._prepare(self._read(), state, job_id, sender, route)

    def reserve(self, state, job_id, sender, route, confirmation):
        with locked(self.folder):
            records = self._read()
            p = self._prepare(records, state, job_id, sender, route)
            need(p["confirmation"] == confirmation, "Approval does not match this action.")
            key = digest([p["run"], job_id])
            records[key] = dict(run=p["run"], job=job_id, state="Unconfirmed", started=timestamp(),
                                sender=sender, recipient=p["recipient"], route=route,
                                confirmation=confirmation)
            self._store(records)
            return p

    def send(self, state, job_id, sender, confirmation):
        need(all(nonempty(os.getenv("ICARUS_SMTP_" + part)) for part in ("HOST", "USER", "PASSWORD")),
             "Local SMTP configuration is incomplete. Nothing was reserved.")
        p = self.reserve(state, job_id, sender, "smtp", confirmation)
        message = build_message(sender, p["recipient"], p["subject"], p["body"], f"{p['run']}.{job_id}")
        receipt = deliver(message)
        self.ack(p["run"], job_id, receipt, timestamp())
        return receipt

    def ack(self, run_id, job_id, receipt, at):
        need(nonempty(receipt) and receipt.isprintable() and len(receipt) <= 256,
             "Provide a provider receipt identifier.")
        public_text(receipt)
        with locked(self.folder):
            records = self._read()
            row = records.get(digest([run_id, job_id]))
            need(row and row["state"] == "Unconfirmed", "No matching pending submission.")
            need(not any(r.get("receipt") == receipt for r in records.values()),
                 "Receipt already recorded.")
            sent = _time(at)
            need(_time(row["started"]) <= sent <= _time(timestamp()), "Check submission time.")
            row.update(state="Submitted", receipt=receipt, submitted=sent.isoformat(),
                       due=(sent + _WEEK).isoformat())
            self._store(records)
            return row

    def result(self, run_id, job_id, outcome, note, at):
        need(outcome in RESULTS and nonempty(note) and len(note) <= 1200,
             "Provide an outcome and short factual note.")
        public_text(note)
        with locked(self.folder):
            records = self._read()
            row = records.get(digest([run_id, job_id]))
            need(row and "receipt" in row, "Verify submission first.")
            when = _time(at)
            result = dict(outcome=outcome, note=note, observed_at=when.isoformat())
            if all(row.get(k) == v for k, v in result.items()):
                return row
            need(_time(row.get("observed_at", row["submitted"])) <= when <= _time(timestamp()),
                 "Check event time.")
            due = _time(row["due"])
            need(outcome != "no-reply" or when >= due, "Wait until the reply window closes.")
            if "outcome" in row:
                need(row["outcome"] == "interested" and outcome == "placed",
                     "A different outcome was already recorded.")
                row["prior_interest"] = {k: row[k] for k in (*result, "late")}
            row.update(result, state="Reviewed result", late=outcome != "no-reply" and when > due)
            self._store(records)
            return row
