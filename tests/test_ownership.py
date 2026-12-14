"""Exercise independent decisions, private tool calls and result boundaries offline."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import crew
from icarus import operators, ownership
from icarus.evidence import Stop, encode, read
from icarus.meter import callback
from icarus.ownership import Ownership
from icarus.runner import put
from icarus.session import _load


EXAMPLES = Path(__file__).resolve().parents[1]/"examples"


def move(action, target="choice", work="My independent test", cash=0, minutes=0):
    return dict(action=action, target=target, work=work, cash=cash, minutes=minutes)


def observed(state, **updates):
    return dict(dict(binding=state["binding"], detail="A pair left early.",
                     status="observed", cash=0, minutes=0), **updates)


class Owners(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.brief = dict(owner="community", goal="Reach new paying pairs who return.",
                          facts="A private pilot.", cash=5, minutes=20)
        self.packet = self.root/"reply.json"
        net = patch("socket.socket.connect", side_effect=AssertionError("Offline only"))
        net.start()
        self.addCleanup(net.stop)

    def start(self, **values):
        self.app = Ownership.start(self.root, dict(self.brief, **values))
        self.assertEqual(self.app.advance()["status"], "pending")
        return self.request()

    def request(self):
        path, = (self.app.folder/"requests").glob("*.json")
        return read(path)

    def submit(self, reply, **metadata):
        put(self.packet, dict(binding=self.request()["binding"], output=reply, **metadata))
        return self.app.advance([self.packet])

    def test_every_owner_can_start_without_tactics_then_reconsider_and_stop(self):
        self.assertEqual(len(operators.TEAM), 16)
        for owner in [*operators.TEAM, "reddit", "discord"]:
            with self.subTest(owner=owner):
                req = self.start(owner=owner)
                p = req["payload"]
                self.assertEqual((p["owner"], p["history"], p["sources"]), (owner, [], []))
                self.assertFalse(p["targets"]["use"] or p["targets"]["research"])
                self.assertNotIn("reading", p)
                self.assertNotIn("premise", encode(req).lower())
                state = self.submit(move("propose", cash=2.01, minutes=18))
                self.assertEqual(state["status"], "awaiting")
                self.assertFalse(list((self.app.folder/"requests").glob("*.json")))
                self.app = Ownership(self.root, self.app.run)
                self.assertEqual(state, self.app.advance())
                observation = observed(state, cash=1.13, minutes=8)
                self.assertNotIn(observation["detail"], encode(req))
                next_state = self.app.advance(event=observation)
                self.assertEqual(next_state["remaining"], dict(cash=3.87, minutes=12))
                p = self.request()["payload"]
                self.assertEqual(p["owner"], owner)
                self.assertEqual(p["history"][-1]["observation"], observation)
                self.assertEqual(self.submit(move("stop", work="The fit is weak."))["status"], "stopped")
                with self.assertRaises(Stop):
                    self.app.advance(event=observation)

    def test_peer_challenge_returns_to_owner_and_never_confers_authority(self):
        self.start()
        self.submit(move("consult", "creators", "What are we missing?"))
        q = self.request()
        self.assertEqual(q["stage"], "peer_creators")
        self.assertEqual(q["payload"]["history"], [])
        self.submit(dict(work="Production is possible. Account use is unclear."))
        p = self.request()["payload"]
        self.assertIn("unclear", p["history"][-1]["advice"])
        self.assertEqual(p["owner"], "community")
        state = self.submit(move("request", "approval", "May we use the account?"))
        with self.assertRaises(Stop):
            self.app.advance(event=observed(state, status="approved"))
        self.app.advance(event=observed(state, status="declined", detail="No."))
        self.assertEqual(self.submit(move("stop"))["status"], "stopped")

    def test_result_bound_to_decision_and_cap_across_restarts(self):
        self.start()
        state = self.submit(move("propose", cash=2, minutes=5))
        for fields in [dict(binding="wrong"), dict(cash=2.01), dict(minutes=6),
                       dict(status="unknown"), dict(status="declined", cash=1),
                       dict(detail=""), dict(send=True), dict(status="observed", minutes=-1)]:
            with self.assertRaises(Stop):
                self.app.advance(event=observed(state, **fields))
            self.assertEqual(_load(self.app.events), [])
        event = observed(state, status="unknown", cash=2, minutes=5)
        self.app.advance(event=event)
        with self.assertRaises(Stop):
            self.submit(move("propose", cash=3.01))
        new = self.submit(move("propose", cash=3, minutes=15))
        self.assertNotEqual(new["binding"], state["binding"])
        with self.assertRaises(Stop):
            self.app.advance(event=event)
        last = self.app.advance(event=observed(new, status="blocked", cash=3, minutes=15))
        self.assertEqual(last["remaining"], dict(cash=0, minutes=0))
        self.assertEqual(len(last["history"]), 2)

    def test_reading_only_goes_to_the_choosing_owner_once(self):
        p = self.start()["payload"]
        key = "ugc-creator-program"
        self.assertIn(key, p["targets"]["read"])
        self.submit(move("read", key))
        p = self.request()["payload"]
        ref = p["reading"]
        self.assertGreater(len(ref["text"]), 100)
        self.assertEqual(ref["sha256"], p["history"][0]["reference"]["sha256"])
        self.submit(move("consult", "paid"))
        self.assertNotIn(ref["text"][:100], str(self.request()["payload"]))
        self.submit(dict(work="Don't buy exposure yet."))
        self.assertNotIn("reading", self.request()["payload"])
        with patch("icarus.reading.bundle", return_value={}):
            with self.assertRaises(Stop):
                self.app.advance()

    def test_optional_calculation_instead_of_mandatory_intake(self):
        example = read(EXAMPLES/"discovery.json")
        tool = example["jobs"][1]
        self.start(owner="social", sources=example["sources"], tools=[
            dict(operator=tool["operator"], data=tool["data"], name="Clips"),
            dict(operator="seo")])
        self.submit(move("use", "T1"))
        p = self.request()["payload"]
        result = p["history"][-1]["result"]
        self.assertEqual(result["operator"], "patterns")
        self.assertTrue(result["artifacts"])
        self.submit(move("use", "T2"))
        self.assertTrue(self.request()["payload"]["history"][-1]["result"]["challenge"])
        self.assertEqual(self.submit(move("propose"))["status"], "awaiting")

    def test_every_tool_can_be_available_without_running_a_batch(self):
        tools = [dict(operator=role) for role in operators.TEAM]
        req = self.start(tools=tools)
        self.assertEqual(set(req["payload"]["targets"]["use"].values()), set(operators.TEAM))
        self.assertEqual(self.submit(move("stop"))["status"], "stopped")

    def test_decision_report_keeps_observations_and_untrusted_text_inert(self):
        self.start(goal="Test the handoff <script>alert(1)</script>")
        state = self.submit(move("propose", target="On-site", work="Try a two-minute demo."))
        self.app.advance(event=observed(state, status="blocked", detail="No access <img src=x>"))
        self.submit(move("stop", work="No further attempts."))
        text = self.app.report.read_text()
        self.assertNotIn("<script>", text)
        self.assertNotIn("<img", text)
        self.assertIn("No access &lt;img", text)
        self.assertLess(text.index("No further attempts."), text.index("Try a two-minute demo."))

    def test_private_data_and_suppressed_evidence_do_not_reach_owner(self):
        req = self.start(sources=[dict(url="https://site.example/person", claim="Sensitive post")],
                         tools=[dict(operator="creators", data=dict(candidates=[
                             dict(source_id="S1", name="Hidden Person", opted_out=True)]))])
        self.assertEqual(req["payload"]["sources"], [])
        self.assertNotIn("Hidden Person", encode(req))
        self.assertNotIn("Sensitive post", encode(req))

    def test_search_is_optional_public_and_scoped(self):
        self.start()
        with self.assertRaises(Stop):
            self.submit(move("research", "methods"))
        public = "How do people discover in-person games?"
        self.start(public_question=public)
        self.submit(move("research", "methods", "private text"))
        req = self.request()
        self.assertEqual(req["stage"], "research")
        self.assertEqual(req["payload"]["assignment"], public)
        self.assertNotIn("private", encode(req))
        url = "https://example.org/observations"
        data = dict(sources=[dict(url=url, claim="An interview.", market="unknown",
                                  published="unknown")], gaps="No results.")
        with self.assertRaises(Stop):
            self.submit(data, operations=1, urls=[])
        self.submit(data, operations=1, urls=[url])
        self.assertIn("An interview.", encode(self.request()))
        self.assertEqual(self.submit(move("stop"))["status"], "stopped")

    @patch("icarus.meter.Provider")
    def test_api_is_metered_replayable_and_rejects_private_research(self, provider):
        app = Ownership.start(self.root, dict(self.brief, public_question="Where do people meet?"),
                              "offline", 4)
        task = ownership.searches(app.current()["setup"])["methods"]
        bad = dict(task, payload=dict(task["payload"], assignment="Private message"))
        with self.assertRaises(Stop):
            callback(app)(**bad)
        provider.assert_not_called()
        service = provider.return_value.request
        service.side_effect = [move("research", "methods"), dict(sources=[], gaps="No evidence."),
                               move("propose"), move("stop")]
        state = app.advance()
        self.assertEqual(state, app.advance())
        self.assertEqual(service.call_count, 3)
        self.assertEqual([c.kwargs["searches"] for c in service.call_args_list], [0, 5, 0])
        with self.assertRaises(Stop):
            app.advance(event=observed(state, binding="invalid"))
        self.assertEqual(app.advance(event=observed(state))["status"], "stopped")
        self.assertEqual(service.call_count, 4)
        self.assertEqual(app.advance()["status"], "stopped")

    def test_invalid_replies_do_not_poison_host_and_turn_limit_is_explicit(self):
        self.start(turns=1)
        for bad in (move("send"), move("consult","community"), move("read","unknown"),
                    move("request",cash=1), move("stop",minutes=1), move("use","T1")):
            with self.assertRaises(Stop):
                self.submit(bad)
        with self.assertRaises(Stop):
            self.submit(move("stop"), operations=1)
        state = self.submit(move("propose"))
        self.assertEqual(self.app.advance(event=observed(state))["status"], "limit")
        self.assertFalse(list((self.app.folder/"requests").glob("*.json")))

    def test_cli_new_assignment_and_read_only_view(self):
        with redirect_stdout(StringIO()) as output:
            crew.main(["own", str(EXAMPLES/"outcome.json")], self.root)
        run = output.getvalue().splitlines()[0].split()[-1]
        with patch.object(Ownership, "advance", side_effect=AssertionError("changed state")):
            with redirect_stdout(StringIO()) as result:
                crew.main(["--run", run, "own", "--show"], self.root)
            self.assertIs(json.loads(result.getvalue())["simulation"], True)
        with self.assertRaises(Stop):
            Ownership(self.root, "../private")
