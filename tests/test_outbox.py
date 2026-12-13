"""Inspect offline drafts with an independent MIME parser."""
from email import policy
from email.parser import BytesParser
import unittest
from unittest.mock import patch

from icarus.evidence import Stop
from icarus.outbox import draft_bytes


FIELDS = dict(to="editor+inbox@filmclub.co", subject="Une idée pour vendredi 🎥",
              body="Hi Zoë,\n\nWould you try this?\nhttps://filmclub.co/caf%C3%A9\nありがとう")


class OutboxTests(unittest.TestCase):
    def test_offline_unsent_single_recipient_plain_text(self):
        with patch("socket.create_connection") as connect:
            raw = draft_bytes(**FIELDS)
            self.assertEqual(raw, draft_bytes(**FIELDS))
        connect.assert_not_called()
        self.assertNotIn(b"\n", raw.replace(b"\r\n", b""))
        message = BytesParser(policy=policy.default).parsebytes(raw)
        self.assertCountEqual(message.keys(), ["X-Unsent", "To", "Subject", "MIME-Version",
                                               "Content-Type", "Content-Transfer-Encoding"])
        self.assertEqual(message["X-Unsent"], "1")
        self.assertEqual([a.addr_spec for a in message["To"].addresses], [FIELDS["to"]])
        self.assertEqual(message["Subject"], FIELDS["subject"])
        self.assertEqual(message.get_content_type(), "text/plain")
        self.assertEqual(message.get_content_charset(), "utf-8")
        self.assertEqual(message.get_content().splitlines(), FIELDS["body"].splitlines())

    def test_invalid_recipient_or_header(self):
        for to in ("a@b.co, second@b.co", "a@b.co\r\nCc: a@b.co", "A <a@b.co>", "a@@b.co"):
            with self.subTest(to=to), self.assertRaises(Stop):
                draft_bytes(**{**FIELDS, "to": to})
        for subject in ("Hi\nBcc: a@b.co", "Hi\rCc: a@b.co", "=?utf-8?q?Hi=0D=0ACc=3A?=",
                        "x" * 501, "Hi\x00"):
            with self.subTest(subject=subject), self.assertRaises(Stop):
                draft_bytes(**{**FIELDS, "subject": subject})

    def test_empty_unsafe_or_incomplete_fields(self):
        for field in FIELDS:
            for value in (None, "", "  ", 42):
                with self.subTest(field=field, value=value), self.assertRaises(Stop):
                    draft_bytes(**{**FIELDS, field: value})
        for field, value in (("to", "TBD@filmclub.co"), ("to", "a@EXAMPLE.com"),
                             ("to", "editor@site.test"), ("subject", "Hi {{first_name}}"),
                             ("subject", "For [name]"), ("body", "See <product link>"),
                             ("body", "Try https://demo.example.org/"),
                             ("body", "Hi $name"), ("body", "Hi *|FNAME|*"),
                             ("body", "Bearer abcdefghijklmn"), ("body", "Hi\x00"),
                             ("body", "bad\ud800")):
            with self.subTest(field=field, value=value), self.assertRaises(Stop):
                draft_bytes(**{**FIELDS, field: value})
