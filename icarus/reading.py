"""Freeze optional passive readings for a private assignment. No discovery or installs."""
from hashlib import sha256
from pathlib import Path
import re
import sqlite3

from . import learning, methods
from .continuous import catalog, feeds, study
from .evidence import Stop, digest, encode, need, public_text


# Reviewed Corey Haines snapshot. Pin the manifest (revision, paths and hashes)
# together with its MIT notice, including when the local checkout is updated.
_INDEX = "75f4b5d37fed5931dea3e5a62946e6740bd8dfcc82e1e86b94cc29fcfcabe89f"
_LICENSE = "b70d71e24e40fce5da8f4b6f9cd862096a048e433db7f3c8cac5e348e6d34591"


def _installed():
    need(digest(methods.INDEX) == _INDEX and
         sha256((methods.ROOT/"LICENSE").read_bytes()).hexdigest() == _LICENSE,
         "Review the changed marketing manifest or license before use.")
    docs = {}
    for job, keys in methods.INDEX["by_job"].items():
        for key, text, url in zip(keys, methods.documents(job), methods.sources(job), strict=True):
            title = next((s[2:] for s in text.splitlines() if s.startswith("# ")), key)
            docs[key] = dict(name=title, text=text, url=url, sha256=methods.INDEX["files"][key]["sha256"])
    return docs


def _approved(folder, snapshot, track, pin):
    # Read only the latest committed catalog. Neither a search lead nor a
    # simulated winner is a source. An older verdict cannot undo an exclusion.
    review = snapshot.get("feedback", {}).get(track, {})
    need(pin not in review.get("excluded", []), "The latest review excluded this reading.")
    row = next((r for r in snapshot["records"] if r["id"] == pin and track in r["tracks"]), None)
    need(row, "Choose an indexed document for this assignment.")
    repo = next((repo for repo, rev in snapshot["sources"].items()
                 if feeds.SLUG.fullmatch(repo) and re.fullmatch("[0-9a-f]{40}", rev)
                 and row["url"].startswith(f"https://github.com/{repo}/blob/{rev}/")), None)
    need(repo, "Use a pinned document from a local study feed.")
    cache = folder/"feeds"/repo
    # Keep Git from following a worktree pointer or walking up to another repo.
    git = cache/".git" if (cache/".git").exists() else cache
    need(git.resolve() == git and (git/"HEAD").is_file() and (git/"objects").is_dir(),
         "Restore the local feed cache.")
    # Reopen the Git objects at the precise commit and recheck the license,
    # document digest, metadata, subject match and safety screen.
    text = catalog.text_for(row, {repo: cache})
    need(sha256(text.encode()).hexdigest() == pin, "Reading content changed.")
    return dict(name=row["name"], text=text, url=row["url"], sha256=pin)


def bundle(root: Path, approvals: list[dict] | None = None) -> dict:
    """Private lookup. Show only IDs and names until a worker chooses a reading."""
    approvals = [] if approvals is None else approvals
    need(isinstance(approvals, list) and len(approvals) <= 8, "Choose up to eight additional readings.")
    menu = learning.menu() if approvals else {}
    for item in approvals:
        need(isinstance(item, dict) and item.keys() == {"study", "track", "sha256"}
             and all(isinstance(v, str) for v in item.values())
             and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,60}", item["study"])
             and item["track"] in menu and re.fullmatch(r"[a-f0-9]{64}", item["sha256"]),
             "Approve a study name, track and exact SHA-256.")
    try:
        docs = _installed()
        snapshots = {}
        for item in approvals:
            folder = Path(root).resolve()/"private"/"continuous"/item["study"]
            if folder not in snapshots:
                db = folder/"study.sqlite3"
                need(db.resolve() == db, "Use a local study without symbolic links.")
                snapshots[folder] = study.load(folder)
            pin = item["sha256"]
            guide = _approved(folder, snapshots[folder], item["track"], pin)
            slug = re.sub("[^a-z0-9-]", "-", guide["name"].lower())[:32]
            key = f"reviewed-{slug}-{pin[:12]}"
            need(key not in docs and all(d["sha256"] != pin for d in docs.values()), "Duplicate reading.")
            need(len(encode(public_text(guide)).encode()) <= 40_000, "Choose a shorter reading.")
            docs[key] = guide
        return docs
    except (OSError, sqlite3.Error, KeyError, TypeError, ValueError, AttributeError, RuntimeError):
        raise Stop("Restore the reviewed references and local study files.") from None
