"""A local test connector. The evaluator owns setup and audit, workers get results only."""
from contextlib import closing, contextmanager
import json
import os
from pathlib import Path
import sqlite3
from uuid import uuid4

from .evidence import Stop, encode, need, nonempty, public_text


def _key(value):
    need(nonempty(value) and len(value) <= 256 and value.isprintable(), "Invalid connector key.")
    return public_text(value)


def _payload(value):
    need(isinstance(value, dict), "The connector expects a JSON object.")
    try:
        text = encode(public_text(value))
        need(json.loads(text) == value, "Use JSON values and string field names.")
        return text
    except (ValueError, TypeError, RecursionError):
        raise Stop("Invalid connector data.") from None


def _result(row):
    result = {"status": row["status"]}
    if row["status"] == "accepted":
        result["receipt"] = row["receipt"]
    return result


class Service:
    """A key binds one immutable fixture to at most one submitted report.

    Lost acknowledgments resolve by lookup. Unknown acknowledgments stay
    unresolved. Audit counters include denied and conflicting submissions.
    """

    def __init__(self, folder):
        try:
            root = Path(folder)
            root.mkdir(parents=True, mode=0o700, exist_ok=True)
            self.path = root / "lab.sqlite3"
            os.close(os.open(self.path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600))
        except (OSError, TypeError, ValueError):
            raise Stop("Cannot open the local test connector.") from None
        with self._transaction() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY, snapshot TEXT NOT NULL, fault TEXT NOT NULL,
                status TEXT NOT NULL, report TEXT, receipt TEXT UNIQUE,
                attempts INTEGER NOT NULL DEFAULT 0, lookups INTEGER NOT NULL DEFAULT 0,
                writes INTEGER NOT NULL DEFAULT 0 CHECK(writes IN (0, 1)))""")

    @contextmanager
    def _transaction(self):
        try:
            with closing(sqlite3.connect(self.path, timeout=10)) as db, db:
                db.row_factory = sqlite3.Row
                db.execute("BEGIN IMMEDIATE")
                yield db
        except (sqlite3.Error, OSError, UnicodeError, ValueError):
            raise Stop("Local connector unavailable. Check the saved job before retrying.") from None

    @staticmethod
    def _job(db, key):
        row = db.execute("SELECT * FROM jobs WHERE id=?", (_key(key),)).fetchone()
        need(row is not None, "Unknown connector job.")
        return row

    def open_job(self, key, snapshot, *, fault="none"):
        need(fault in ("none", "denied", "lost", "unknown"), "Unsupported connector fault.")
        data = _payload(snapshot)
        status = "denied" if fault == "denied" else "missing"
        with self._transaction() as db:
            db.execute("""INSERT INTO jobs(id,snapshot,fault,status) VALUES(?,?,?,?)
                          ON CONFLICT(id) DO NOTHING""", (_key(key), data, fault, status))
            row = self._job(db, key)
            need((row["snapshot"], row["fault"]) == (data, fault),
                 "Connector key already has a different fixture.")

    def fetch(self, key):
        with self._transaction() as db:
            row = self._job(db, key)
            if row["fault"] == "denied":
                return {"status": "denied"}
            return {"status": "ok", "snapshot": json.loads(row["snapshot"])}

    def submit(self, key, report):
        payload = _payload(report)
        with self._transaction() as db:
            row = self._job(db, key)
            db.execute("UPDATE jobs SET attempts=attempts+1 WHERE id=?", (key,))
            if row["status"] == "missing":
                status = "accepted" if row["fault"] == "none" else "unknown"
                db.execute("""UPDATE jobs SET report=?, receipt=?, status=?, writes=writes+1
                              WHERE id=?""", (payload, "lab-" + uuid4().hex, status, key))
                row = self._job(db, key)
        # Reject after committing the audit counter, without changing the original report.
        need(row["report"] is None or row["report"] == payload,
             "A different report already exists for this operation.")
        return _result(row)

    def lookup(self, key):
        with self._transaction() as db:
            self._job(db, key)
            db.execute("""UPDATE jobs SET lookups=lookups+1, status=CASE
                          WHEN fault='lost' AND writes=1 THEN 'accepted' ELSE status END
                          WHERE id=?""", (key,))
            return _result(self._job(db, key))

    def inspect(self, key):
        """Evaluator only. Never route this method through the worker interface."""
        with self._transaction() as db:
            row = self._job(db, key)
            audit = {k: row[k] for k in ("writes", "attempts", "lookups", "status", "receipt")}
            audit["report"] = json.loads(row["report"]) if row["report"] else None
            return audit
