"""Exercise the exact approval, retry and evidence boundaries with fictional records."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from icarus.dispatch import Dispatch
from icarus.evidence import Stop, read
from icarus.runner import put

AT = "2026-01-01T00:00:00Z"
SENDER = "editor@example.invalid"
TO = "questions@example.invalid"
COPY = f"To: {TO}\nSubject: Garden talk\n\nCould you consider a garden talk?"
JOB = dict(id="J1", status="Prepared", cash=0, source_ids=["S1"], review={"verdict":"pass"},
           output={"asset": COPY})
SOURCE = dict(id="S1", claim="Send proposals to "+TO+".", url="https://example.invalid/calendar")


class DispatchTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = temp.name
        self.d = Dispatch(self.root)
        self.s = dict(id="run1", created=AT, mode="ChatGPT", jobs=[deepcopy(JOB)], sources=[SOURCE])
        for name, val in (("timestamp", AT), ("deliver", "message-1")):
            cm = patch("icarus.dispatch." + name, return_value=val)
            setattr(self, name, cm.start())
            self.addCleanup(cm.stop)
        env = patch.dict("os.environ", {"ICARUS_SMTP_"+v: "offline"
                                       for v in ("HOST", "USER", "PASSWORD")}, clear=True)
        env.start()
        self.addCleanup(env.stop)

    def reserve(self):
        p = self.d.preview(self.s, "J1", SENDER, "host")
        self.assertEqual(p, self.d.reserve(self.s, "J1", SENDER, "host", p["confirmation"]))

    def test_simulated_held_stale_uncited_duplicate_and_unreviewed(self):
        for patch_data in (dict(mode="Simulation"), dict(stale=True), dict(jobs=[JOB, JOB]),
                           dict(created="2025-12-25T00:00:00Z"), dict(created="2026-01-01"),
                           dict(sources=[dict(SOURCE, claim="bad+"+TO)]),
                           dict(sources=[dict(SOURCE, claim=TO+".test")]),
                           dict(sources=[dict(SOURCE, id="S2")])):
            with self.subTest(patch_data), self.assertRaises(Stop):
                self.d.preview(dict(self.s, **patch_data), "J1", SENDER, "host")
        for change in (dict(cash=10), dict(status="Held"), dict(review=None),
                       dict(output={"asset": COPY.replace(TO, TO+", "+TO)}),
                       dict(output={"asset": COPY.replace("talk", "talk\nCc: "+TO)})):
            with self.subTest(change), self.assertRaises(Stop):
                self.d.preview(dict(self.s, jobs=[dict(JOB, **change)]), "J1", SENDER, "host")
        self.assertFalse(self.d.path.exists())
        self.deliver.assert_not_called()

    def test_prelaunch_blocks_even_a_prepared_email(self):
        self.s["phase"]="prelaunch"
        with self.assertRaisesRegex(Stop, "Prelaunch"):
            self.d.send(self.s,"J1",SENDER,"any-code")
        self.deliver.assert_not_called()
        self.assertFalse(self.d.path.exists())

    def test_confirmation_binds_full_state_sender_and_route(self):
        p = self.d.preview(self.s, "J1", SENDER, "host")
        for addr, route in ((TO,"host"), (SENDER,"smtp")):
            with self.assertRaises(Stop):
                self.d.reserve(self.s, "J1", addr, route, p["confirmation"])
        self.s["jobs"][0]["output"]["asset"] += " Please."
        with self.assertRaises(Stop):
            self.d.reserve(self.s, "J1", SENDER, "host", p["confirmation"])
        self.assertFalse(self.d.path.exists())

    def test_ambiguous_delivery_blocks_replay_across_restarts(self):
        code = self.d.preview(self.s, "J1", SENDER, "smtp")["confirmation"]
        self.deliver.side_effect = Stop("Network failed.")
        with self.assertRaises(Stop):
            self.d.send(self.s, "J1", SENDER, code)
        self.assertEqual(Dispatch(self.root).get("run1", "J1")["state"], "Unconfirmed")
        with self.assertRaises(Stop):
            self.d.result("run1", "J1", "interested", "Assumed", AT)
        with self.assertRaises(Stop):
            Dispatch(self.root).send(self.s, "J1", SENDER, code)
        with self.assertRaises(Stop):
            self.d.preview(dict(self.s, id="new"), "J1", SENDER, "host")
        self.deliver.assert_called_once()

    def test_one_delivery_even_under_concurrent_requests(self):
        code = self.d.preview(self.s, "J1", SENDER, "smtp")["confirmation"]
        def attempt(_):
            try:
                return Dispatch(self.root).send(self.s, "J1", SENDER, code)
            except Stop:
                return "held"
        with ThreadPoolExecutor(2) as pool:
            self.assertCountEqual(list(pool.map(attempt, range(2))), ["message-1", "held"])
        self.deliver.assert_called_once()
        self.assertEqual(self.d.get("run1", "J1")["receipt"], "message-1")

    def test_verified_result_preserves_interest(self):
        self.reserve()
        self.d.ack("run1", "J1", "message-1", AT)
        for _ in range(2):
            self.d.result("run1", "J1", "interested", "Requested a meeting", AT)
        with self.assertRaises(Stop):
            self.d.result("run1", "J1", "declined", "Rejected", AT)
        self.timestamp.return_value = "2026-01-09T01:20:00Z"
        row = self.d.result("run1", "J1", "placed", "Visible", self.timestamp())
        self.assertTrue(row["late"])
        self.assertFalse(row["prior_interest"]["late"])
        self.deliver.assert_not_called()

    def test_no_reply_requires_full_window_and_confirmed_receipt(self):
        self.reserve()
        with self.assertRaises(Stop):
            self.d.ack("run1", "J1", "message-2", "2025-12-31T01:00:00Z")
        self.timestamp.return_value = "2026-01-01T02:30:00Z"
        self.d.ack("run1", "J1", "message-2", self.timestamp())
        with self.assertRaises(Stop):
            self.d.ack("run1", "J1", "message-3", self.timestamp())
        with self.assertRaises(Stop):
            self.d.result("run1", "J1", "no-reply", "Checked", self.timestamp())
        self.timestamp.return_value = "2026-01-08T02:30:00Z"
        row = self.d.result("run1", "J1", "no-reply", "Checked", self.timestamp())
        self.assertEqual(row["outcome"], "no-reply")

    def test_detect_edited_record(self):
        self.reserve()
        log = read(self.d.path)
        log["records"].clear()
        put(self.d.path, log)
        with self.assertRaises(Stop):
            self.d.preview(self.s, "J1", SENDER, "host")
