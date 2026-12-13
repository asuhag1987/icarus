"""Fictional MP4 headers exercise file handling, not playback."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from icarus.evidence import Stop, read
from icarus.screening import reveal, start


class Screening(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.root = self.base / "screen"
        self.manifest = self.base / "cuts.json"
        self.judge = self.base / "judge.json"
        self.cuts = [dict(name="Studio North", path="secret-1.mp4"),
                     dict(name="AI draft $35", path="secret-2.MP4")]
        for n, cut in enumerate(self.cuts):
            (self.base / cut["path"]).write_bytes(b"\x00\x00\x00\x10ftypisom" + bytes([n]))
        self.write_manifest()

    def write_manifest(self, goal="Which invitation works for <readers>?", cuts=None):
        self.manifest.write_text(json.dumps(dict(goal=goal, cuts=self.cuts if cuts is None else cuts)))

    def prepare(self):
        folder = start(self.root, self.manifest)
        self.vote = dict(read(folder / "review.json"), pick="B", reason="More specific.",
                         observations=dict(A="I missed the date.", B="The opening drew me in."))
        self.judge.write_text(json.dumps(self.vote))
        return folder

    def test_blind_files_and_mapping(self):
        with patch("icarus.screening.secrets.SystemRandom.shuffle", side_effect=list.reverse):
            folder = self.prepare()
        self.assertEqual(self.root.stat().st_mode & 0o777, 0o700)
        self.assertEqual({p.name for p in folder.iterdir()}, {"Screen.html", "review.json", "A.mp4", "B.mp4"})
        page = (folder / "Screen.html").read_text()
        self.assertIn("&lt;readers&gt;", page)
        self.assertIn(self.vote["binding"], page)
        for private in ["Studio North", "AI draft", "$35", "secret-", "key.json", str(self.base)]:
            self.assertNotIn(private, page + (folder / "review.json").read_text())
        for letter, source in zip("AB", reversed(self.cuts)):
            self.assertIn(f'src="{letter}.mp4"', page)
            self.assertEqual((folder / f"{letter}.mp4").read_bytes(),
                             (self.base / source["path"]).read_bytes())
        result = reveal(self.root, self.judge)
        self.assertEqual(result["winner"], "Studio North")
        self.assertEqual(result["names"]["A"], "AI draft $35")
        self.assertEqual(result["observations"], self.vote["observations"])
        self.judge.write_text(json.dumps(dict(self.vote, pick="reject")))
        self.assertIsNone(reveal(self.root, self.judge)["winner"])

    def test_tampered_clips_page_template_and_key(self):
        folder = self.prepare()
        for path in folder.iterdir():
            with self.subTest(file=path.name):
                old = path.read_bytes()
                path.write_bytes(old + b"!")
                with self.assertRaises(Stop):
                    reveal(self.root, self.judge)
                path.write_bytes(old)
        key = self.root / "key.json"
        doc = read(key)
        doc["key"]["names"]["B"] = "Changed name"
        key.write_text(json.dumps(doc))
        with self.assertRaises(Stop):
            reveal(self.root, self.judge)

    def test_no_cross_screening_or_incomplete_votes(self):
        folder = self.prepare()
        other = self.base / "other"
        start(other, self.manifest)
        with self.assertRaises(Stop):
            reveal(other, self.judge)
        with self.assertRaises(Stop):
            start(self.root, self.manifest)
        with self.assertRaises(Stop):
            reveal(self.root, folder / "review.json")
        for patch_vote in [dict(pick="C"), dict(reason=" "), dict(pick="AB"), dict(extra=True),
                           dict(observations=dict(A="Note")), dict(observations=dict(A=" ", B="Note"))]:
            self.judge.write_text(json.dumps(dict(self.vote, **patch_vote)))
            with self.assertRaises(Stop):
                reveal(self.root, self.judge)

    def test_inputs_and_cleanup(self):
        a, b = self.cuts
        source = self.base / a["path"]
        (self.base / "linked.mp4").symlink_to(source)
        (self.base / "duplicate.mp4").write_bytes(source.read_bytes())
        (self.base / "empty.mp4").write_bytes(b"")
        for path in [str(source), "../secret-1.mp4", "linked.mp4", "duplicate.mp4",
                     "empty.mp4", "https://invalid.test/movie.mp4", "cuts.json", a["path"]]:
            with self.subTest(path=path), self.assertRaises(Stop):
                self.write_manifest(cuts=[a, dict(b, path=path)])
                start(self.root, self.manifest)
            self.assertFalse(self.root.exists())
        for cuts in [[a], self.cuts * 7, [a, dict(b, name=" STUDIO  north ")], [a, dict(b, name="")]]:
            self.write_manifest(cuts=cuts)
            with self.assertRaises(Stop):
                start(self.root, self.manifest)
        for goal in [" ", "Studio North wins", "AI or human?", "Compare with secret-2.MP4", "Was it worth $35?"]:
            self.write_manifest(goal=goal)
            with self.assertRaises(Stop):
                start(self.root, self.manifest)
