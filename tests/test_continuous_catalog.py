"""Real local Git objects exercise discovery without network or model calls."""
import hashlib
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from icarus.continuous import catalog
from icarus.evidence import Stop
from icarus.learning import menu


ROOT = Path(__file__).resolve().parents[1]
MIT = (ROOT / "references/marketing/LICENSE").read_text()
SKILL = """---
name: reddit-practice
description: >-
  Relevant to Reddit and
  Discord moderators.
license: MIT
---

Before offering a demo, check venue rules.
"""


class CatalogTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "repo"
        self.root.mkdir()
        self.roots = {"fictional-team/skills": self.root}
        self.git("init", "--quiet")
        self.write("LICENSE", MIT)

    def git(self, *args):
        return subprocess.check_output(["git", "-c", "user.name=Test", "-c", "user.email=test@example.org",
                                        "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null",
                                        *args], cwd=self.root, stderr=subprocess.DEVNULL).decode().strip()

    def write(self, path, text):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    def snapshot(self):
        self.git("add", ".")
        self.git("commit", "-qm", "Snapshot")
        return self.git("rev-parse", "HEAD")

    def test_revisions_dedup_and_pinned_passive_text(self):
        skill = "\ufeff" + SKILL.replace("\n", "\r\n")
        self.write("rooms/SKILL.md", skill)
        self.write("duplicate/SKILL.md", skill)
        sha = self.snapshot()
        initial, = catalog.scan(self.roots)
        self.assertEqual(set(initial), {"name", "license", "url", "tracks", "id"})
        self.assertEqual(set(initial["tracks"]), {"reddit", "discord"})
        self.assertEqual(initial["id"], hashlib.sha256(skill.encode()).hexdigest())
        self.assertIn("/blob/" + sha + "/", initial["url"])
        self.assertNotIn("Before offering", str(initial))
        self.write("duplicate/SKILL.md", SKILL + "New revision.")
        self.assertEqual(catalog.scan(self.roots), [initial])
        self.snapshot()
        self.assertEqual(len(catalog.scan(self.roots)), 2)
        self.assertEqual(catalog.text_for(initial, self.roots), skill)
        for bad in (dict(initial, id="0"*64), dict(initial, license="Other"),
                    dict(initial, tracks=["paid"]),
                    dict(initial, url=initial["url"].replace(sha, "HEAD"))):
            with self.assertRaises(Stop):
                catalog.text_for(bad, self.roots)

    def test_bare_snapshot_attached_references_and_all_tracks(self):
        self.write("rooms/skill.md", SKILL)
        self.write("rooms/references/guide.md", "# Ad tracking")
        self.write("other/references/lost.md", "# Reddit")
        self.write("rooms/scripts/demo.md", "# Reddit")
        self.write("rooms/references/runner.py", "raise RuntimeError()")
        for role, topic in {
            "one": "Video reference analysis, organic social, social listening, customer research.",
            "two": "Influencer rights and disclosure, partnerships, paid acquisition.",
            "three": "Technical SEO, search intent, AI search, app store localization."
        }.items():
            self.write(role+"/SKILL.md", f"---\nname: {role}\ndescription: {topic}\n---\nReading.")
        self.snapshot()
        bare = self.root.parent/"snapshot"
        self.git("clone", "--bare", "--quiet", str(self.root), str(bare))
        roots = {"fictional-team/skills": bare}
        rows = catalog.scan(roots)
        self.assertEqual(len(rows), 5)
        for role in menu():
            self.assertTrue(catalog.ranked(rows, role), role)
        first = catalog.ranked(rows, "reddit")[0]
        self.assertEqual(first["name"], "reddit-practice")
        ref = next(row for row in rows if "/" in row["name"])
        self.assertEqual(catalog.text_for(ref, roots), "# Ad tracking")
        with self.assertRaises(Stop):
            catalog.ranked(rows, "unknown")

    def test_no_unlicensed_or_conflicting_terms(self):
        self.write("restricted/SKILL.md", SKILL)
        self.write("restricted/LICENSE.txt", "All rights reserved")
        self.write("other/SKILL.md", SKILL.replace("MIT", "Proprietary"))
        self.write("allowed/SKILL.md", SKILL)
        self.write("allowed/references/test.md", "# Discord\nSPDX-License-Identifier: CC-BY-NC-4.0")
        self.snapshot()
        only, = catalog.scan(self.roots)
        self.assertIn("/allowed/SKILL.md", only["url"])
        self.write("LICENSE", MIT + "\nPrivate projects only.\n")
        self.snapshot()
        self.assertEqual(catalog.scan(self.roots), [])

    def test_untrusted_files_stay_out(self):
        self.write("name/SKILL.md", SKILL.replace("reddit-practice", "not a slug"))
        self.write("malformed/SKILL.md", SKILL.replace("license: MIT", "license: MIT\nlicense: MIT"))
        self.write("secret/SKILL.md", SKILL + "sk-" + "0"*30)
        self.write("blocked/SKILL.md", SKILL + "ClawdAuthenticatorTool")
        self.write("long/SKILL.md", SKILL + "a"*100_001)
        self.write("ignored.md", SKILL)
        (self.root/"SKILL.md").symlink_to("ignored.md")
        self.snapshot()
        self.assertEqual(catalog.scan(self.roots), [])
        with self.assertRaises(Stop):
            catalog.scan({"../elsewhere": self.root})
        with self.assertRaises(Stop):
            catalog.scan({"test/repo": self.root/"name"})

    def test_apache_and_conflicting_parent_license(self):
        apache = (ROOT/"licenses/SkillCorpus-Apache-2.0.txt").read_text()
        self.write("LICENSE", apache)
        self.write("rooms/SKILL.md", SKILL.replace("license: MIT", "license: Apache-2.0"))
        self.write("mixed/SKILL.md", SKILL)
        self.snapshot()
        only, = catalog.scan(self.roots)
        self.assertEqual(only["license"], "Apache-2.0")
        self.write("LICENSE", apache + "\nDo not redistribute.\n")
        self.snapshot()
        self.assertEqual(catalog.scan(self.roots), [])
