"""Exercise paid request boundaries without a key, SDK or network."""
from concurrent.futures import ThreadPoolExecutor
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from icarus import practice, research
from icarus.evidence import Stop, digest
from icarus.meter import callback
from icarus.model import TEXT, record
from icarus.runner import locked
from icarus.session import Exchange, _load, _seal
from icarus.work import Work


def task(index):
    return dict(stage="social_draft", instructions="Private assignment", payload=dict(turn=index),
                schema=record(reason=TEXT))


class Meter(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.session = Work(tmp.name, "0123456789ab")
        self.session.folder.mkdir(parents=True)
        self.meter = self.session.folder / "meter"
        self.setup = dict(id=self.session.run, mode="API", created="2026-01-01T00:00:00Z",
                          profile=dict(phase="prelaunch", public_question="Where are readers?"),
                          adaptive=dict(model="test", calls=2, closed=False))
        network = patch("socket.socket.connect", side_effect=AssertionError("Offline only"))
        network.start()
        self.addCleanup(network.stop)
        factory = patch("icarus.meter.Provider")
        self.provider = factory.start()
        self.addCleanup(factory.stop)
        self.send = self.provider.return_value.request
        self.send.return_value = dict(reason="Ready")

    def resume(self, **changes):
        data = dict(self.setup, adaptive=dict(self.setup["adaptive"], **changes))
        _seal(self.session.config, dict(setup=data))
        return callback(self.session)

    def test_reply_survives_interruption_before_exchange_save(self):
        folder, run = self.session.folder, self.session.run
        with locked(folder):
            first = Exchange(folder, run, self.resume())
            self.provider.assert_not_called()
            with patch("icarus.session._seal", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
                first.ask(**task(1))
            second = Exchange(folder, run, self.resume())
            self.assertEqual(second.ask(**task(1)), dict(reason="Ready"))
            second.ask(**task(2))
            self.assertEqual(self.resume()(**task(2)), dict(reason="Ready"))
            with self.assertRaisesRegex(Stop, "exhausted"):
                self.resume()(**dict(task(2), instructions="Different assignment"))
        self.assertEqual(self.provider.call_count, 2)
        self.assertEqual(self.send.call_count, 2)
        self.assertTrue(all(c.kwargs["searches"] == 0 for c in self.send.call_args_list))
        self.assertEqual(set(_load(self.meter / "usage.json")["calls"]),
                         {digest([run, task(i)]) for i in (1, 2)})

    def test_one_limit_even_across_concurrent_callbacks(self):
        self.resume()
        def attempt(i):
            try:
                return callback(self.session)(**task(i))
            except Stop:
                return None

        with ThreadPoolExecutor(max_workers=6) as pool:
            self.assertTrue(all(pool.map(attempt, [0] * 5)))
            self.assertEqual(sum(map(bool, pool.map(attempt, range(1, 8)))), 1)
        self.assertEqual(self.send.call_count, 2)

    def test_unknown_outcome_blocks_all_further_requests(self):
        self.send.side_effect = TimeoutError("confidential provider error")
        with self.assertRaisesRegex(Stop, "No retry") as failure:
            self.resume()(**task(1))
        self.assertNotIn("confidential", str(failure.exception))
        for i in (1, 2):
            with self.assertRaisesRegex(Stop, "Unconfirmed"):
                self.resume()(**task(i))
        self.send.assert_called_once()
        for path in self.meter.glob("*.json"):
            self.assertNotIn("confidential", path.read_text())
            self.assertNotIn("Private assignment", path.read_text())

    def test_missing_key_is_free_but_interrupted_request_counts(self):
        self.provider.side_effect = Stop("Missing local key.")
        with self.assertRaisesRegex(Stop, "local key"):
            self.resume(calls=1)(**task(1))
        self.provider.side_effect = None
        self.send.side_effect = KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):
            self.resume(calls=1)(**task(1))
        with self.assertRaisesRegex(Stop, "Unconfirmed"):
            self.resume(calls=1)(**task(1))
        self.send.assert_called_once()

    def test_prelaunch_api_only_and_immutable_allowance(self):
        for invalid in (True, 0, 1.5, 120):
            with self.assertRaises(Stop):
                self.resume(calls=invalid)
        with self.assertRaises(Stop):
            self.resume(model="")
        with patch.dict(self.setup, mode="ChatGPT"), self.assertRaises(Stop):
            self.resume()
        with patch.dict(self.setup["profile"], phase="operating"), self.assertRaises(Stop):
            self.resume()
        self.provider.assert_not_called()
        self.resume()(**task(1))
        for changes in (dict(calls=119), dict(model="other")):
            with self.assertRaisesRegex(Stop, "original"):
                self.resume(**changes)(**task(2))
        (self.meter / "usage.json").unlink()
        with self.assertRaises(Stop):
            self.resume()(**task(2))
        self.send.assert_called_once()

    def test_only_approved_public_searches_receive_tools(self):
        first = research.search(self.setup)
        followup = research.search(self.setup, "access")
        study = practice.research(practice.TOPICS[0], self.setup["created"])
        for query in (first, followup, study):
            with self.assertRaises(Stop):
                self.resume(closed=True)(**query)
            for changes in (dict(instructions="Include private context"), dict(schema=task(0)["schema"]),
                            dict(payload=dict(query["payload"], assignment="Private assignment"))):
                with self.assertRaises(Stop):
                    self.resume()(**dict(query, **changes))
        self.provider.assert_not_called()
        self.send.side_effect = [dict(sources=[], gaps="Unknown")] * 2 + [dict(sources=[])]
        for query in (first, followup, study):
            self.resume(calls=3)(**query)
            self.provider.assert_called_with("test", max_calls=1, prelaunch=True, allow_gaps=True)
            self.send.assert_called_with(**query, searches=5)
        self.assertEqual(self.provider.call_count, 3)
