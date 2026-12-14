"""Validate public research replies and recognize approved, bounded searches."""
from . import practice
from .evidence import encode, need, nonempty, validate_sources
from .model import RESEARCH_SCHEMA
from .workforce import checked, question


# Follow-up searches contain no model-authored query or private context.
LENSES = {
    "demand":"Investigate independent observations of the audience's existing behaviour and unmet needs.",
    "access":"Investigate practical entry requirements, restrictions and evidence against feasibility.",
    "alternatives":"Find overlooked alternatives with materially different dependencies. Seek primary evidence.",
    "replication":"Investigate whether comparable attempts could be repeated, and where they failed."
}


def findings(value, limit=6):
    """Absence of evidence is a finding, not a reason to invent a second source."""
    checked(value, RESEARCH_SCHEMA)
    rows = [dict(row, id=f"S{i}") for i, row in enumerate(value["sources"], 1)]
    validate_sources(rows)
    need(len(rows) <= limit and nonempty(value["gaps"]), f"Supply up to {limit} sources and gaps.")
    return dict(sources=rows, gaps=value["gaps"])


def search(setup, lens=""):
    task = question(setup["profile"], setup["created"])
    if lens:
        task["instructions"] += " " + LENSES[lens]
    return task


def permitted_search(setup, task, authorized=None):
    config = setup["adaptive"]
    if config.get("closed") or "strategy" in config or config.get("operate"):
        return False
    return practice.public_task(task) or any(
        encode(search(setup, k)) == encode(task) for k in ("", *LENSES))
