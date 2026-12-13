"""Optional, dated founder notes stay local and retain provenance."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from icarus.evidence import Stop
from icarus.recall import load_notes

TODAY = "2026-11-01"
NOTE = dict(date="2026-10-25", source="Interview", claim="Access is unconfirmed.")


class Recall(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "notes.json"

    def load(self, notes, today=TODAY):
        self.path.write_text(json.dumps(notes), encoding="utf-8")
        return load_notes(self.path, today)

    def test_optional_file_and_inclusive_expiry(self):
        self.assertEqual(load_notes(None, TODAY), [])
        self.assertEqual(self.load([]), [])
        current = dict(NOTE, date=TODAY, expires=TODAY)
        expired = dict(NOTE, expires="2026-10-31")
        later = dict(NOTE, expires="2026-12-01")
        self.assertEqual(self.load([current, expired, NOTE, later]), [current, NOTE, later])

    def test_bounds_apply_before_filtering(self):
        notes = [dict(NOTE, source="s" * 160, claim="c" * 800)] * 12
        self.assertEqual(self.load(notes), notes)
        with self.assertRaises(Stop):
            self.load(notes + [dict(NOTE, expires=NOTE["date"])])
        for change in (dict(source="s" * 161), dict(claim="c" * 801)):
            with self.subTest(change=change), self.assertRaises(Stop):
                self.load([dict(NOTE, expires=NOTE["date"], **change)])

    def test_rejects_malformed_notes_and_dates(self):
        for notes in (NOTE, [None], [{}], [dict(NOTE, extra=True)], [dict(NOTE, source=" ")],
                      [dict(NOTE, claim=5)], [dict(NOTE, date=42)], [dict(NOTE, expires=None)],
                      [dict(NOTE, date="2026-02-29")], [dict(NOTE, expires="2026-10-01")],
                      [dict(NOTE, date="20261101")], [dict(NOTE, date="2026-11-02")],
                      [dict(NOTE, expires="2026-11-01T12:00:00")]):
            with self.subTest(notes=notes), self.assertRaises(Stop):
                self.load(notes)
        with self.assertRaises(Stop):
            self.load([NOTE], today="invalid")

    def test_unreadable_input_does_not_echo_private_data(self):
        with self.assertRaises(Stop):
            load_notes(self.path, TODAY)
        for raw in (b'{"private":', b'\xff', b' ' * 2_000_001):
            self.path.write_bytes(raw)
            with self.assertRaises(Stop) as error:
                load_notes(self.path, TODAY)
            self.assertNotIn("private", str(error.exception))

    def test_rejects_invalid_unicode_and_possible_credentials(self):
        for claim in ("\ud800", "Bearer " + "x" * 20):
            with self.subTest(claim=claim), self.assertRaises(Stop):
                self.load([dict(NOTE, claim=claim)])
