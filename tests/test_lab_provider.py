"""No model access. Simulate timeout, duplicate delivery, and parallel capacity."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from icarus.evidence import Stop
from icarus.lab_provider import LabProvider
from icarus.lab_sources import discovery
from icarus.model import record, TEXT
from icarus.runner import locked
from icarus.session import Exchange, _load


def task(index):
    return dict(stage="perform", instructions="A private operation", payload={"trial":index},
                schema=record(result=TEXT))


class PaidLab(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.factory = Mock()
        self.send = self.factory.return_value.request
        self.send.return_value = {"result":"private output"}
        network = patch("socket.socket.connect", side_effect=AssertionError("No live connections"))
        network.start()
        self.addCleanup(network.stop)

    def callback(self, limit=2, model="model"):
        return LabProvider(self.folder, model, limit, self.factory)

    def test_exchange_resume_and_durable_limit(self):
        with locked(self.folder):
            for i in [1,1,2]:
                exchange = Exchange(self.folder, "run", self.callback())
                self.assertEqual(exchange.ask(**task(i)), {"result":"private output"})
        with self.assertRaisesRegex(Stop, "exhausted"):
            self.callback()(**task(3))
        for altered in [self.callback(3), self.callback(model="next")]:
            with self.assertRaisesRegex(Stop, "original"):
                altered(**task(3))
        with self.assertRaisesRegex(Stop, "previously attempted"):
            self.callback()(**task(1))
        self.assertEqual(self.send.call_count, 2)
        self.assertTrue(all(c.kwargs["searches"]==0 for c in self.send.call_args_list))
        self.assertTrue(all(c.kwargs["max_calls"]==1 for c in self.factory.call_args_list))
        self.assertNotIn("private",self.callback().path.read_text())

    def test_identical_public_calls_share_one_request(self):
        query = discovery(dict(kind="funnel",topics=["ordering","identity"]), "2026-01-01")
        callback = self.callback()
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(lambda _: callback(**query),range(15)))
        results[0].clear()
        self.assertEqual(results[1], {"result":"private output"})
        self.send.assert_called_once_with(**query, searches=5)

    def test_public_assignment_cannot_leak_a_private_instruction(self):
        query = discovery(dict(kind="attribution",topics=[]), "2026-01-01")
        for changes in ({"stage":"other"}, {"instructions":"secret details"},
                        {"payload":dict(query["payload"],assignment="Read this private data")},
                        {"payload":dict(query["payload"],private=True)}, {"schema":task(1)["schema"]}):
            with self.assertRaises(Stop):
                self.callback()(**dict(query,**changes))
        self.factory.assert_not_called()

    def test_timeout_consumes_budget_never_retries_or_logs_exception(self):
        self.send.side_effect = TimeoutError("private text")
        with self.assertRaises(Stop) as failed:
            self.callback(1)(**task(1))
        self.assertNotIn("private", str(failed.exception))
        meter = self.callback(1).path
        self.assertNotIn("private", meter.read_text())
        self.assertIn("unconfirmed", meter.read_text())
        for index in (1,2):
            with self.assertRaises(Stop):
                self.callback(1)(**task(index))
        self.send.assert_called_once()

    def test_interrupted_reservation_survives_restart(self):
        self.send.side_effect = KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):
            self.callback()(**task(1))
        self.assertIn("reserved", self.callback().path.read_text())
        with self.assertRaises(Stop):
            self.callback()(**task(1))
        self.send.assert_called_once()

    def test_concurrent_instances_never_overbook(self):
        for invalid in (0,-1,86,True,1.0):
            with self.assertRaises(Stop):
                self.callback(invalid)

        def call(i):
            try:
                self.callback(4)(**task(i))
                return True
            except Stop:
                return False

        with ThreadPoolExecutor(max_workers=8) as pool:
            self.assertEqual(sum(pool.map(call, range(24))), 4)
        self.assertEqual(len(_load(self.callback(4).path)["calls"]),4)
        self.assertEqual(self.send.call_count,4)

    def test_setup_failure_precedes_reservation(self):
        self.factory.side_effect=Stop("No local key.")
        with self.assertRaises(Stop):
            self.callback(1)(**task(1))
        self.assertFalse(self.callback().path.exists())
        self.factory.side_effect=None
        self.callback(1)(**task(1))
        self.send.assert_called_once()
