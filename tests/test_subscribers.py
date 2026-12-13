"""Synthetic billings. No live accounts, model calls or external writes."""
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import crew
from icarus import simulation
from icarus.evidence import Stop
from icarus.runner import put
from icarus.session import Session
from icarus.subscribers import summarize, decide


def day(n):
    return (datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(days=n)).isoformat()


def row(event, n=0, who="visitor-1"):
    return dict(job="A", visitor=who, session="session", at=day(n), event=event)


def buyer(who="visitor-1", n=0):
    return [row(k, n, who) for k in ("visit", "start", "subscribe")]


class Subscribers(unittest.TestCase):
    def test_dedup_order_timezone_renewal_and_cancel_ties(self):
        a = buyer() + [row("visit", 3), row("start", 4), row("renew", 7),
                       dict(row("renew"), session="billing", at="2026-01-31T05:30:00+05:30")]
        b = buyer("b") + [row(k, 30, "b") for k in ("renew", "refund", "cancel")]
        c = buyer("c") + [row("renew", 30.01, "c")]
        d = buyer("d") + [row("renew", 30, "d"), row("cancel", 31, "d")]
        rows = (a+b+c+d+[row("visit", 0, "e")])*2
        summary = summarize(rows[::-1], "A", day(31))
        self.assertEqual(summary, dict(arrivals=5, starts=4, paid=4, matured=4, retained=2,
                                       refunds=1, cancellations=1, horizon_days=30))
        self.assertNotIn("visitor-1", str(summary))
        result = decide(summary, 12.5)
        self.assertEqual(result["decision"], "Retest")
        self.assertEqual(result["cost_per_retained"], 6.25)

    def test_maturity_observed_per_first_payment(self):
        rows = buyer() + [row("renew", 1)] + buyer("b", 1) + [row("renew", 2, "b")]
        partial = summarize(rows, "A", day(2), horizon_days=2)
        self.assertEqual((partial["paid"], partial["matured"], partial["retained"]), (2, 1, 1))
        self.assertEqual(decide(partial, 1)["decision"], "Wait")
        self.assertIsNone(decide(partial, 1)["cost_per_retained"])
        self.assertEqual(summarize(rows, "A", day(3), horizon_days=2)["retained"], 2)

    def test_inclusive_horizon_and_exit_overrides(self):
        for tail, expected in [([], 0), ([row("renew", 30)], 1),
                               ([row("renew", 30.00001)], 0),
                               ([row("renew", 1), row("refund", 2)], 0),
                               ([row("renew", 1), row("cancel", 30)], 0),
                               ([row("refund")], 0)]:
            with self.subTest(tail=tail):
                report = summarize(buyer()+tail, "A", day(40))
                self.assertEqual(report["retained"], expected)

    def test_bad_data_does_not_become_a_failed_campaign(self):
        for rows in ([row("start")], [row("subscribe")], [row("renew")], [row("cancel")],
                     [row("refund")], [row("return")], [row("visit", 41)],
                     [dict(row("visit"), job="B")], [dict(row("visit"), extra="bad")],
                     [dict(row("visit"), session="name@example.invalid")],
                     [dict(row("visit"), at="2026-01-01")], buyer()+[row("renew")],
                     buyer()+[row("subscribe", 1)], buyer()+[row("cancel", 1), row("renew", 2)],
                     buyer()+[row("refund"), row("renew", 1)]):
            with self.subTest(rows=rows), self.assertRaises(Stop):
                summarize(rows, "A", day(40))
        for horizon in (False, 0, 366, 1.5):
            with self.assertRaises(Stop):
                summarize([], "A", day(40), horizon_days=horizon)

    def test_bottleneck_and_invalid_costs(self):
        for n, expected in enumerate(("Check access", "Diagnose", "Diagnose", "Rework")):
            result = decide(summarize(buyer()[:n], "A", day(30)), 2)
            self.assertEqual(result["decision"], expected)
            self.assertIsNone(result["cost_per_retained"])
        empty = summarize([], "A", day(40))
        for cost in (-1, float("nan"), float("inf"), True, "1"):
            with self.assertRaises(Stop):
                decide(empty, cost)
        for bad in ({}, dict(empty, paid=1), dict(empty, retained=True)):
            with self.assertRaises(Stop):
                decide(bad, 0)


class Measure(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for guard in (patch("socket.socket.connect", side_effect=AssertionError("Offline only")),
                      patch("icarus.session.timestamp", return_value=day(60))):
            guard.start()
            self.addCleanup(guard.stop)

    def prepare(self, phase="operating"):
        def mock_worker(stage, instructions, payload, schema):
            answer = simulation.ask(stage, instructions, payload, schema)
            if phase == "prelaunch" and stage == "produce":
                answer.update(accepted=dict(response="Receipt", next_action="Check it."),
                              blocked=dict(response="Denied", next_action="Stop."))
            return answer
        profile = dict(simulation.profile(), phase=phase)
        s = Session.new(self.root, profile, 1, dict(cash=100, minutes=120), "API", created=day(-1))
        s.advance(callback=mock_worker)
        rows = [dict(r, job=s.run+"-J1", session="opaque-session") for r in buyer()+[row("renew", 7)]]
        return s, dict(rows=rows, placement="placement-ref", placed_at=day(0),
                       cost=5, horizon_days=30, as_of=day(30))

    def test_cli_persists_only_aggregates_and_informs_next_plan(self):
        s, packet = self.prepare()
        path = self.root / "cohort.json"
        put(path, packet)
        with redirect_stdout(StringIO()):
            crew.main(["measure", "J1", str(path), "--record"], root=self.root)
        result = s.read()["jobs"][0]["result"]
        self.assertEqual(result["kind"], "subscriptions")
        self.assertEqual(result["cost_per_retained"], 5)
        self.assertEqual(result["paid"], result["retained"])
        self.assertNotIn("returned", result)
        self.assertEqual(s.memory(s.current()["setup"]["profile"])[1][0]["result"], result)
        report = (s.folder / "Team.html").read_text()
        for label in ("First payments", "Retained subscribers", "Cost per retained subscriber"):
            self.assertIn(label, report)
        for private in ("visitor-1", "opaque-session", "placement-ref"):
            self.assertNotIn(private, s.record.read_text()+report)

    def test_preview_immature_overrun_and_placement_guards(self):
        s, packet = self.prepare()
        before = s.record.read_bytes()
        partial = dict(packet, as_of=day(29))
        self.assertEqual(s.measure("J1", partial)["result"]["decision"], "Wait")
        for bad in (partial, dict(packet, placement=""), dict(packet, placed_at=day(1)),
                    dict(packet, as_of=day(61)), dict(packet, min_hours=24)):
            with self.assertRaises(Stop):
                s.measure("J1", bad, record=True)
        with patch("icarus.dispatch.Dispatch.get", return_value={"outcome":"interested"}):
            with self.assertRaisesRegex(Stop, "confirmed placement"):
                s.measure("J1", packet, record=True)
        self.assertEqual(s.record.read_bytes(), before)
        over = s.measure("J1", dict(packet, cost=101), record=True)
        self.assertEqual(over["result"]["decision"], "Pause")
        self.assertEqual(s.memory(s.current()["setup"]["profile"])[0], [])

    def test_job_cannot_switch_between_returns_and_subscriptions(self):
        for paid_first in (False, True):
            s, paid = self.prepare()
            visits = dict(paid, rows=paid["rows"][:2], min_hours=24, max_hours=168, require_continue=False)
            del visits["horizon_days"]
            first, second = (paid, visits) if paid_first else (visits, paid)
            s.measure("J1", first, record=True)
            with self.assertRaisesRegex(Stop, "matching cohort"):
                s.measure("J1", dict(second, as_of=day(31)), record=True)

    def test_prelaunch_cannot_import_payments_as_real(self):
        s, packet = self.prepare("prelaunch")
        self.assertTrue(s.measure("J1", packet)["preview"])
        with self.assertRaisesRegex(Stop, "Rehearsals"):
            s.measure("J1", packet, record=True)
        self.assertIsNone(s.read()["jobs"][0]["result"])
