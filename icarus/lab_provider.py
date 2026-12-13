"""Explicitly metered, isolated model calls for a single qualification."""
from concurrent.futures import Future
from copy import deepcopy
from pathlib import Path
from threading import Lock

from .evidence import Stop, digest, need, nonempty, public_text
from .lab_sources import discovery
from . import portfolio
from .provider import Provider
from .runner import locked
from .session import _load, _seal

_STAGES = ("diagnose", "research", "distill", "perform", "recover")


def _public_request(task):
    """Only a complete request built from the public vocabulary may use web tools."""
    if portfolio.public_task(task):
        return True
    payload = task["payload"]
    assignment, date = payload.get("assignment"), payload.get("as_of")
    need(nonempty(assignment) and nonempty(date), "Missing public assignment.")
    focus = assignment.partition(" Focus on ")[2].removesuffix(".")
    topics = focus.split(", ") if focus else []
    return any(task == discovery(dict(kind=k, topics=topics),date)
               for k in ("funnel", "attribution", "retention"))


class LabProvider:
    """Exchange owns the response cache. This journal stores no prompts or outputs."""

    def __init__(self, folder, model, allow_calls, provider_factory=Provider):
        need(type(allow_calls) is int and 1 <= allow_calls <= 85, "Allow one to 85 requests.")
        need(nonempty(model), "Specify a model.")
        self.model = public_text(model)
        self.limit = allow_calls
        self.factory = provider_factory
        self.path = Path(folder) / "meter" / "usage.json"
        self.guard = Lock()
        self.pending = {}

    def _record(self, key, stage, state):
        # The qualification lock is already held by the driver. The separate
        # meter lock permits parallel workers without oversubscribing a slot.
        folder = self.path.parent
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        with locked(folder):
            policy = digest([self.model, self.limit])
            if self.path.exists():
                ledger = _load(self.path)
            else:
                need(not (folder.parent/"responses.json").exists(), "Missing qualification meter.")
                ledger = dict(policy=policy, limit=self.limit, calls={})
            need(ledger["policy"] == policy, "Resume with the original model and call allowance.")
            calls = ledger["calls"]
            if state == "reserved":
                need(key not in calls, "Request previously attempted. Reconcile before retrying.")
                need(len(calls) < self.limit, "Qualification call allowance exhausted.")
            else:
                need(calls.get(key, {}).get("state") == "reserved", "Missing request reservation.")
            calls[key] = dict(stage=stage, state=state)
            _seal(self.path, ledger)

    def _send(self, key, task):
        stage = task["stage"]
        # Check credentials and SDK locally before reserving a paid operation.
        client = self.factory(self.model, max_calls=1, timeout=300)
        self._record(key, stage, "reserved")
        try:
            limit = 10 if task["instructions"] == portfolio._SEARCH else 8 if task["schema"]==portfolio.AUDIT else 5
            result = client.request(**task, searches=limit if stage == "research" else 0)
        except Exception:
            self._record(key, stage, "unconfirmed")
            raise Stop("Qualification request failed. Check configuration and usage. No retry.") from None
        self._record(key, stage, "received")
        return result

    def __call__(self, *, stage, instructions, payload, schema):
        need(stage in _STAGES and isinstance(payload, dict), "Invalid qualification task.")
        task = public_text(dict(stage=stage, instructions=instructions, payload=payload, schema=schema))
        need(stage != "research" or _public_request(task), "Unrecognized public research request.")
        key = digest(task)
        with self.guard:
            first = key not in self.pending
            receipt = self.pending.setdefault(key, Future())
        if first:
            try:
                receipt.set_result(self._send(key, task))
            except BaseException as exc:
                receipt.set_exception(exc)
        return deepcopy(receipt.result())
