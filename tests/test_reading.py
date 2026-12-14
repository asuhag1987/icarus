"""Private reading menu and explicit approvals on fictional local Git and SQLite data."""
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from icarus import methods, reading
from icarus.continuous import catalog, feeds, study
from icarus.evidence import Stop, digest, public_text

REPO = "fictional-team/reading"
TEXT = """---
name: community-guide
description: Reddit practice
---
A fictional guide for a fictional venue.
"""
PIN = sha256(TEXT.encode()).hexdigest()
APPROVAL = dict(study="fiction", track="reddit", sha256=PIN)


class Installed(unittest.TestCase):
    def test_all_installed_no_lookup_or_refresh(self):
        with patch.object(study, "load") as load, patch.object(feeds, "refresh") as refresh:
            docs = reading.bundle(Path("."))
            self.assertEqual(docs, reading.bundle(Path("."), []))
            load.assert_not_called()
            refresh.assert_not_called()
        self.assertEqual(len(docs), 19)
        self.assertEqual(docs.keys(), methods.INDEX["files"].keys())
        self.assertIn("UGC", docs["ugc-creator-program"]["name"])
        for key, guide in docs.items():
            self.assertEqual(guide.keys(), {"name", "text", "url", "sha256"})
            self.assertEqual(guide["sha256"], sha256(guide["text"].encode()).hexdigest())
            self.assertEqual(guide["url"], methods.URL + methods.INDEX["files"][key]["source"])
            public_text(guide)

    def test_changed_manifest_and_license(self):
        with patch.dict(methods.INDEX, revision="0"*40), self.assertRaises(Stop):
            reading.bundle(Path("."))
        with TemporaryDirectory() as temp, patch.object(methods, "ROOT", Path(temp)):
            (Path(temp)/"LICENSE").write_text("MIT License\nDifferent terms.")
            with self.assertRaisesRegex(Stop, "license"):
                reading.bundle(Path("."))

    def test_only_exact_approvals(self):
        with patch.object(study, "load") as load:
            for bad in (False, {}, APPROVAL, [APPROVAL]*9, [None], [dict(APPROVAL, cycle=1)],
                        [dict(APPROVAL, study="../other")], [dict(APPROVAL, track=[])],
                        [dict(APPROVAL, track="bogus")], [dict(APPROVAL, sha256=PIN[:12])]):
                with self.subTest(bad=bad), self.assertRaises(Stop):
                    reading.bundle(Path("."), bad)
            load.assert_not_called()


class Reviewed(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.folder = self.root/"private"/"continuous"/"fiction"
        self.cache = self.folder/"feeds"/REPO
        self.cache.mkdir(parents=True)
        self.git("init", "-q")
        (self.cache/"LICENSE").write_bytes((methods.ROOT/"LICENSE").read_bytes())
        (self.cache/"SKILL.md").write_text(TEXT)
        self.git("add", ".")
        self.git("commit", "-qm", "Snapshot")
        self.rev = self.git("rev-parse", "HEAD")
        self.row, = catalog.scan({REPO: self.cache})
        self.snapshot = dict(records=[self.row], sources={REPO: self.rev}, leads=[], feedback={})
        self.save(1)

    def git(self, *args):
        return subprocess.check_output(["git", "-c", "user.name=Test", "-c", "user.email=test@example.org",
                                        "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null",
                                        *args], cwd=self.cache).decode().strip()

    def save(self, cycle, **changes):
        row = dict(self.snapshot, **changes)
        db = sqlite3.connect(self.folder/"study.sqlite3")
        with db:
            db.execute("CREATE TABLE IF NOT EXISTS runs (cycle INTEGER PRIMARY KEY, data TEXT, checksum TEXT)")
            db.execute("INSERT INTO runs VALUES (?, ?, ?)", (cycle, json.dumps(row), digest(row)))
        db.close()

    def test_approved_reads_commit_not_worktree(self):
        (self.cache/"SKILL.md").write_text("New revision")
        self.git("commit", "-qam", "New revision")
        docs = reading.bundle(self.root, [APPROVAL])
        self.assertEqual(len(docs), 20)
        guide = docs["reviewed-community-guide-"+PIN[:12]]
        self.assertEqual(guide, dict(name="community-guide", url=self.row["url"], text=TEXT, sha256=PIN))
        for bad in ([dict(APPROVAL, sha256="a"*64)], [dict(APPROVAL, track="discord")], [APPROVAL]*2):
            with self.assertRaises(Stop):
                reading.bundle(self.root, bad)

    def test_current_exclusion_and_leads(self):
        self.save(2, feedback={"reddit": {"excluded": [PIN]}})
        with self.assertRaisesRegex(Stop, "excluded"):
            reading.bundle(self.root, [APPROVAL])
        self.save(3, records=[], leads=[self.row])
        with self.assertRaises(Stop):
            reading.bundle(self.root, [APPROVAL])

    def test_license_source_and_content_rechecked(self):
        for i, changes in enumerate((dict(records=[dict(self.row, license="Apache-2.0")]),
                                     dict(sources={REPO: "0"*40}), dict(sources={})), 2):
            self.save(i, **changes)
            with self.assertRaises(Stop):
                reading.bundle(self.root, [APPROVAL])
        self.save(5)
        with patch.object(catalog, "text_for", return_value="Not the approved text"), self.assertRaises(Stop):
            reading.bundle(self.root, [APPROVAL])

    def test_oversize_reading_is_rejected_intact(self):
        (self.cache/"SKILL.md").write_text(TEXT + "x"*40_000)
        self.git("commit", "-qam", "Larger revision")
        row, = catalog.scan({REPO: self.cache})
        self.save(2, records=[row], sources={REPO: self.git("rev-parse", "HEAD")})
        with self.assertRaisesRegex(Stop, "shorter"):
            reading.bundle(self.root, [dict(APPROVAL, sha256=row["id"])])

    def test_symlinks_are_not_accepted(self):
        for path in (self.cache, self.folder/"study.sqlite3"):
            target = path.rename(self.root/path.name)
            path.symlink_to(target)
            with self.assertRaises(Stop):
                reading.bundle(self.root, [APPROVAL])
            path.unlink()
            target.rename(path)
