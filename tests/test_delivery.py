"""Transport checks with no accounts or network access."""
from email import policy
from email.message import EmailMessage
from email.parser import BytesParser
import os
import ssl
import unittest
from unittest.mock import MagicMock, patch

from icarus.delivery import build_message, deliver
from icarus.evidence import Stop


FIELDS = dict(sender="from+tag@example.org", recipient="someone@example.net",
              subject="An idea for Friday", body="Two choices.\nWhich one would you pick? 🎬",
              job="test-01")
ENV = dict(ICARUS_SMTP_HOST="smtp.example.org", ICARUS_SMTP_USER="member",
           ICARUS_SMTP_PASSWORD="test-only")


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, ENV, clear=True)
        env.start()
        self.addCleanup(env.stop)
        self.factory = MagicMock()
        self.client = self.factory.return_value.__enter__.return_value
        self.client.send_message.return_value = {}
        self.message = build_message(**FIELDS)

    def test_exact_email_and_stable_id(self):
        parsed = BytesParser(policy=policy.default).parsebytes(self.message.as_bytes())
        self.assertEqual(parsed["From"], FIELDS["sender"])
        self.assertEqual(parsed["To"], FIELDS["recipient"])
        self.assertEqual(parsed["Subject"], FIELDS["subject"])
        self.assertEqual(parsed.get_content_type(), "text/plain")
        self.assertEqual(parsed.get_content().splitlines(), FIELDS["body"].splitlines())
        self.assertEqual(parsed["Message-ID"], build_message(**FIELDS)["Message-ID"])
        for name, value in FIELDS.items():
            changed = build_message(**{**FIELDS, name: "a" + value})
            self.assertNotEqual(parsed["Message-ID"], changed["Message-ID"])

    def test_one_submission_and_one_envelope_recipient(self):
        with patch("icarus.delivery.smtplib.SMTP_SSL", self.factory):
            self.assertEqual(deliver(self.message), self.message["Message-ID"])
        self.factory.assert_called_once()
        self.assertEqual(self.factory.call_args.args, ("smtp.example.org", 465))
        context = self.factory.call_args.kwargs["context"]
        self.assertTrue(context.check_hostname)
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
        self.client.login.assert_called_once_with("member", "test-only")
        self.client.send_message.assert_called_once_with(
            self.message, from_addr=FIELDS["sender"], to_addrs=[FIELDS["recipient"]])

    def test_header_injection_lists_and_invalid_job(self):
        for name in ("sender", "recipient"):
            for value in ("first@example.org,other@example.org", "a@example.org\r\nCc: x@y.co",
                          "Person <p@example.org>", "á@example.org", "a@@b.co", "a..b@x.co",
                          "a@b.c:443", "x@y.z\n", None):
                with self.subTest(field=name, value=value), self.assertRaises(Stop):
                    build_message(**{**FIELDS, name: value})
        for name, value in (("subject", "Hello\nBcc: a@b.co"), ("subject", "hello\rX: y"),
                            ("body", ""), ("job", "../a"), ("job", "a\nb")):
            with self.subTest(field=name, value=value), self.assertRaises(Stop):
                build_message(**{**FIELDS, name: value})

    def test_unbuilt_and_modified_messages_never_connect(self):
        for change in ("Cc", "Bcc", "Resent-To", "X-Test"):
            message = build_message(**FIELDS)
            message[change] = "other@example.org"
            with self.assertRaises(Stop):
                deliver(message, smtp_factory=self.factory)
        self.message.set_content("Changed")
        for message in (self.message, EmailMessage(), None):
            with self.assertRaises(Stop):
                deliver(message, smtp_factory=self.factory)
        self.factory.assert_not_called()

    def test_each_missing_setting_prevents_connection(self):
        for field in ENV:
            with patch.dict(os.environ, {field: ""}), self.assertRaises(Stop):
                deliver(self.message, smtp_factory=self.factory)
        self.factory.assert_not_called()

    def test_unconfirmed_sends_hide_errors_and_never_retry(self):
        for target in (self.factory, self.client.login, self.client.send_message):
            target.side_effect = OSError("test-only")
            with self.assertRaises(Stop) as caught:
                deliver(self.message, smtp_factory=self.factory)
            self.assertNotIn("test-only", str(caught.exception))
            self.assertIsNone(caught.exception.__context__)
            target.assert_called_once()
            target.side_effect = None
            target.reset_mock()
        self.client.send_message.return_value = {"someone@example.net": (550, b"test-only")}
        with self.assertRaises(Stop):
            deliver(self.message, smtp_factory=self.factory)
        self.client.send_message.assert_called_once()

    def test_quit_failure_after_acceptance_does_not_trigger_resubmission(self):
        self.factory.return_value.__exit__.side_effect = OSError("closed")
        self.assertEqual(deliver(self.message, smtp_factory=self.factory), self.message["Message-ID"])
        self.client.send_message.assert_called_once()
