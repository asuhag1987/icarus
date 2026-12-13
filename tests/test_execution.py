"""Exercise the offline partner desk using only synthetic, temporary jobs."""
from email import policy
from email.parser import BytesParser
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from icarus.evidence import Stop, read
from icarus.execution import operate


def prospect(number):
    key = f"P{number}"
    url = f"https://example.org/partners/{key}"
    return dict(id=key, name=f"Club {number}", handle=f"@club{number}",
                profile=url, contact_url=url + "/contact", example_url=url + "/notes",
                mode="platform" if number == 2 else "email",
                contact="Club inbox" if number == 2 else f"club{number}@fictional-origami.co",
                example="Paper crane class", evidence="Members follow folding tutorials.",
                rates="Unknown", caution="Confirm timing.")


def draft(key, writer):
    if key == "P4":
        return dict(subject="", body="", invitation="", production="",
                    skip="The next class is outside the trial window.")
    return dict(subject=f"A folding idea for {key}", body=f"Could we share fold {writer} with {key}?",
                invitation="Try the first fold.", production="Link to the illustrated guide.", skip="")


class ExecutionTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.home = self.root / "desk"
        self.outbox = self.home / "outbox"
        self.job = self.home / "job.json"
        spec = dict(assignment="Prepare folding club inquiries.", goal="Invite new folders.",
                    facts="The guide includes illustrations.", sender="Paper Lab", limits="Inquiry only.",
                    destination="https://example.org/fold", slots=2, ceiling_cents=10000,
                    max_each_cents=6000,
                    craft=dict(method="Ask about a specific lesson.",
                               sources=[dict(url=f"https://example.org/note/{n}", claim=f"Lesson {n}")
                                        for n in (1, 2)]),
                    prospects=[prospect(n) for n in range(1, 5)])
        self.source = self.write("assignment", spec)
        operate(self.home, "start", [self.source])

    def write(self, name, data):
        path = self.root / (name + ".json")
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def entries(self, home):
        answers = []
        for n in (0, 1):
            request = read(home / f"writer{n}.json")
            output = {key: draft(key, n) for key in request["output"]}
            answers.append(self.write(f"{home.name}-answer{n}",
                                      dict(binding=request["binding"], output=output)))
        return answers

    def compare(self):
        operate(self.home, "compare", self.entries(self.home))
        self.review = read(self.home / "review.json")
        picks = dict(P1="A", P2="B", P3="A", P4="reject")
        self.votes = {k: dict(pick=v, reason="Timing and relevance.") for k, v in picks.items()}
        self.verdict = dict(binding=self.review["binding"], output=self.votes)

    def finish(self):
        self.compare()
        operate(self.home, "finish", [self.write("verdict", self.verdict)])

    def observe(self, key, kind, receipt, **fields):
        event = dict(id=key, kind=kind, receipt=receipt, evidence="Club note " + receipt, **fields)
        operate(self.home, "observe", [self.write("event", event)])

    def states(self):
        return {r["id"]: r["state"] for r in read(self.home / "queue.json")}

    def test_blind_review_to_unsent_files(self):
        self.finish()
        primary, other = [read(self.home / f"writer{n}.json")["payload"] for n in (0, 1)]
        self.assertTrue(primary.pop("method"))
        self.assertEqual(primary, other)
        self.assertNotIn("method", self.review["payload"])
        for packet in (primary, other, self.review):
            self.assertNotIn(prospect(1)["contact"], json.dumps(packet))
        self.assertEqual(self.states(), dict(P1="Draft", P2="Draft", P3="Reserve"))
        self.assertCountEqual(self.outbox.iterdir(), [self.outbox / "P1.eml", self.outbox / "P2.txt"])
        choices = self.review["payload"]["choices"]
        message = BytesParser(policy=policy.default).parsebytes((self.outbox / "P1.eml").read_bytes())
        self.assertEqual(message["X-Unsent"], "1")
        self.assertEqual(message["To"], prospect(1)["contact"])
        self.assertEqual(message["Subject"], choices["P1"]["A"]["subject"])
        self.assertEqual(message.get_content().strip(), choices["P1"]["A"]["body"])
        self.assertEqual((self.outbox / "P2.txt").read_text().strip(), choices["P2"]["B"]["body"])

    def test_invalid_skipped_or_repeated_verdict_cannot_change_job(self):
        self.compare()
        before = self.job.read_bytes()
        invalid = [dict(self.verdict, binding="stale"),
                   dict(self.verdict, output={"P1": self.votes["P1"]})]
        for vote in (None, {}, dict(pick="A", reason="Skipped."), dict(pick="C", reason="Unknown."),
                     dict(pick="reject", reason=" "), dict(pick="reject", reason="Timing.", extra=True)):
            invalid.append(dict(self.verdict, output=dict(self.votes, P4=vote)))
        for answer in invalid:
            with self.subTest(answer=answer), self.assertRaises(Stop):
                operate(self.home, "finish", [self.write("invalid", answer)])
            self.assertEqual(self.job.read_bytes(), before)
            self.assertFalse(self.outbox.exists())
        verdict = self.write("valid", self.verdict)
        operate(self.home, "finish", [verdict])
        with self.assertRaises(Stop):
            operate(self.home, "finish", [verdict])

    def test_reject_all_is_final_without_outreach(self):
        self.compare()
        for vote in self.votes.values():
            vote["pick"] = "reject"
        operate(self.home, "finish", [self.write("none", self.verdict)])
        operate(self.home, "replay", [])
        self.assertEqual(self.states(), {})
        self.assertEqual(list(self.outbox.iterdir()), [])

    @patch("icarus.execution.secrets.randbits", return_value=0)
    def test_same_choices_in_another_job_require_fresh_review(self, _order):
        self.compare()
        second = self.root / "second"
        operate(second, "start", [self.source])
        with self.assertRaises(Stop):
            operate(second, "compare", self.entries(self.home))
        operate(second, "compare", self.entries(second))
        with self.assertRaises(Stop):
            operate(second, "finish", [self.write("old", self.verdict)])

    def test_exclusion_promotes_reserve_and_replay_rebuilds_exports_only(self):
        self.finish()
        self.observe("P1", "exclude", "withdrawal")
        self.assertEqual(self.states(), dict(P2="Draft", P3="Draft"))
        self.assertFalse((self.outbox / "P1.eml").exists())
        self.assertNotIn(prospect(1)["contact"], (self.home / "Desk.html").read_text())
        expected = {p: p.read_bytes() for p in (self.home / "queue.json", self.home / "Desk.html",
                                                self.outbox / "P2.txt", self.outbox / "P3.eml")}
        for path in expected:
            path.unlink()
        (self.outbox / "P1.txt").write_text("Stale withdrawn copy")
        self.source.unlink()
        before = self.job.read_bytes()
        operate(self.home, "replay", [])
        self.assertEqual(self.job.read_bytes(), before)
        self.assertFalse((self.outbox / "P1.txt").exists())
        self.assertEqual({p: p.read_bytes() for p in expected}, expected)

    def test_sent_closed_and_duplicate_receipts(self):
        self.finish()
        self.observe("P2", "sent", "outgoing")
        self.assertFalse((self.outbox / "P2.txt").exists())
        self.assertEqual(self.states(), dict(P1="Draft", P2="Awaiting reply", P3="Reserve"))
        with self.assertRaises(Stop):
            self.observe("P2", "sent", "duplicate-send")
        self.observe("P2", "declined", "reply")
        before = self.job.read_bytes()
        for args in (("P1", "sent", "reply"), ("P2", "sent", "retry"), ("P4", "sent", "skipped")):
            with self.subTest(args=args), self.assertRaises(Stop):
                self.observe(*args)
            self.assertEqual(self.job.read_bytes(), before)
        self.assertEqual(self.states(), dict(P1="Draft", P3="Draft"))

    def test_quotes_require_proof_and_share_one_ceiling(self):
        self.finish()
        checks = dict(fits=True, accepts=True, access=True, proof=True)
        for bad in (dict(fee_cents=-1), dict(fee_cents=True), dict(fee_cents=50, proof="yes")):
            with self.subTest(bad=bad), self.assertRaises(Stop):
                self.observe("P1", "quote", "invalid", **dict(checks, **bad))
        self.observe("P1", "quote", "over-individual", fee_cents=6001, **checks)
        self.assertEqual(self.states(), dict(P1="Over limit", P2="Draft", P3="Draft"))
        self.observe("P1", "quote", "pending", fee_cents=6000, **dict(checks, proof=None))
        self.assertEqual(self.states(), dict(P1="Verify", P2="Draft", P3="Draft"))
        self.observe("P1", "quote", "verified", fee_cents=6000, **checks)
        self.observe("P2", "quote", "too-high", fee_cents=4001, **checks)
        self.assertEqual(self.states(), dict(P1="Review quote", P2="Over limit", P3="Draft"))
        self.observe("P2", "quote", "exact", fee_cents=4000, **checks)
        self.assertEqual(self.states(), dict(P1="Review quote", P2="Review quote", P3="Reserve"))
        self.assertEqual(list(self.outbox.iterdir()), [])
        self.observe("P1", "quote", "no-link", fee_cents=6000, **dict(checks, access=False))
        self.assertEqual(self.states(), dict(P1="Pass", P2="Review quote", P3="Draft"))

    def test_stage_guards_and_tampered_job(self):
        with self.assertRaises(Stop):
            operate(self.home, "start", [self.source])
        with self.assertRaises(Stop):
            operate(self.home, "replay", [])
        self.finish()
        with self.assertRaises(Stop):
            operate(self.home, "replay", [self.source])
        with self.assertRaises(Stop):
            operate(self.home, "unknown", [])
        record = read(self.job)
        record["data"]["spec"]["slots"] = 3
        self.job.write_text(json.dumps(record))
        with self.assertRaises(Stop):
            operate(self.home, "replay", [])
        self.assertFalse((self.outbox / "P3.eml").exists())

    def test_only_current_drafts_can_be_marked_sent(self):
        self.finish()
        before = self.job.read_bytes()
        with self.assertRaises(Stop):
            self.observe("P3", "sent", "unreleased")
        self.assertEqual(self.job.read_bytes(), before)
        self.observe("P2", "unavailable", "closed")
        self.observe("P3", "sent", "released")
        self.assertEqual(self.states(), dict(P1="Draft", P3="Awaiting reply"))
