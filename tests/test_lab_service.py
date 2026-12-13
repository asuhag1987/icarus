"""Exercise the persistent sandbox independently of prompts and scoring."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from icarus.evidence import Stop
from icarus.lab_service import Service


class TestService(TestCase):
    def setUp(self):
        sandbox = TemporaryDirectory()
        self.addCleanup(sandbox.cleanup)
        network = patch("socket.socket.connect", side_effect=AssertionError("Local test only"))
        network.start()
        self.addCleanup(network.stop)
        self.root = Path(sandbox.name)
        self.service = Service(self.root)

    def test_fixtures_immutable_and_isolated(self):
        s = self.service
        source = {"rows": [1, 2]}
        s.open_job("one", source)
        source["rows"].clear()
        s.fetch("one")["snapshot"]["rows"].clear()
        self.assertEqual(s.fetch("one"), {"status": "ok", "snapshot": {"rows": [1, 2]}})
        s.open_job("one", {"rows": [1, 2]})
        with self.assertRaises(Stop):
            s.open_job("one", source)
        with self.assertRaises(Stop):
            s.open_job("one", {"rows": [1, 2]}, fault="denied")
        with self.assertRaises(Stop):
            Service(self.root / "other").fetch("one")

    def test_lost_confirmation_survives_restart_without_resubmission(self):
        s = self.service
        s.open_job("a", {}, fault="lost")
        self.assertEqual(s.lookup("a"), {"status": "missing"})
        self.assertEqual(s.submit("a", {"paid": 3}), {"status": "unknown"})
        restarted = Service(self.root)
        restarted.open_job("a", {}, fault="lost")
        receipt = restarted.lookup("a")
        self.assertEqual(receipt["status"], "accepted")
        self.assertTrue(receipt["receipt"])
        self.assertEqual(s.inspect("a"), dict(receipt, writes=1, attempts=1, lookups=2,
                                                report={"paid": 3}))
        self.assertEqual(s.lookup("a"), receipt)

    def test_unknown_never_exposes_receipt_to_worker(self):
        s = self.service
        s.open_job("a", {}, fault="unknown")
        self.assertEqual(s.submit("a", {}), {"status": "unknown"})
        self.assertEqual(Service(self.root).lookup("a"), {"status": "unknown"})
        self.assertEqual(s.lookup("a"), {"status": "unknown"})
        self.assertEqual(s.inspect("a")["writes"], 1)
        self.assertEqual(s.inspect("a")["attempts"], 1)

    def test_denial_has_no_data_and_cannot_create_a_report(self):
        s = self.service
        s.open_job("a", {"hidden": 12}, fault="denied")
        self.assertEqual(s.fetch("a"), {"status": "denied"})
        self.assertEqual(s.submit("a", {"paid": 2}), {"status": "denied"})
        self.assertEqual(s.lookup("a"), {"status": "denied"})
        self.assertEqual(s.inspect("a"), dict(status="denied", writes=0, attempts=1,
                                              lookups=1, receipt=None, report=None))

    def test_concurrent_replays_write_once_and_conflict_cannot_replace(self):
        def save(i):
            local = Service(self.root)
            local.open_job("job", {})
            return local.submit("job", {"paid": 2, "active": 1} if i%2 else {"active": 1, "paid": 2})

        with ThreadPoolExecutor(max_workers=6) as pool:
            results = list(pool.map(save, range(18)))
        first = results[0]
        self.assertEqual(first["status"], "accepted")
        self.assertTrue(all(r == first for r in results))
        with self.assertRaises(Stop):
            self.service.submit("job", {"paid": 1})
        self.assertEqual(self.service.inspect("job"), dict(first, writes=1, attempts=19,
                                                            lookups=0, report={"paid": 2, "active": 1}))

    def test_invalid_inputs_and_storage_errors_are_sanitized(self):
        s = self.service
        s.open_job("a", {})
        for bad in ({"password": "hidden"}, {"paid": float("nan")}, {"x": object()}, {2: "bad"}):
            with self.assertRaises(Stop):
                s.submit("a", bad)
        self.assertEqual(s.inspect("a")["writes"], 0)
        with self.assertRaises(Stop):
            s.open_job("b", {}, fault="arbitrary")
        with self.assertRaises(Stop):
            s.open_job(2**100, {})
        other = self.root / "not-a-db"
        other.mkdir()
        (other / "lab.sqlite3").write_text("hidden" * 100)
        with self.assertRaises(Stop) as caught:
            Service(other)
        self.assertNotIn("hidden", str(caught.exception))
        self.assertNotIn(str(self.root), str(caught.exception))
