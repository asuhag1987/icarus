"""Locked directories and atomic file writes for resumable runs."""
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import os
import tempfile

from .evidence import encode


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
