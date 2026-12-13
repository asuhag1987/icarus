"""The prelaunch allocator must move real capacity, including after multiple failures."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import Mock

from icarus.allocation import allocate
from icarus.evidence import Stop


def amount(cash, minutes):
    return dict(cash=cash, minutes=minutes)


def job(key, cash, minutes, **changes):
    row = dict(id=key, title="Opportunity " + key, status="Rehearsed", proof="checked-" + key,
               cash=cash, minutes=minutes)
    return dict(row, **changes)


def outcome(receipt, status, cash=0, minutes=0):
    return dict(status=status, actual=amount(cash, minutes), receipt=receipt)


class Allocation(TestCase):
    def test_reserves_first_then_reassigns_until_only_unaffordable_work_remains(self):
        jobs = [job("A", 6, 50), job("B", 4, 40), job("C", 6, 20),
                job("D", 5, 45), job("E", 4, 30)]
        original = deepcopy(jobs)
        responses = {
            "A": outcome("r1", "blocked", 1, 5),
            "B": outcome("r2", "accepted", 4, 40),
            "D": outcome("r3", "blocked", 1, 10),
            "E": outcome("r4", "accepted", 3, 30),
        }
        calls = []

        def execute(task):
            calls.append(task["id"])
            task.clear()
            return responses[calls[-1]]

        report = allocate(jobs, amount(10, 90), execute)
        self.assertEqual(jobs, original)
        self.assertEqual(calls, ["A", "B", "D", "E"])
        self.assertEqual(report["waiting"], ["C"])
        self.assertEqual(report["spent"], amount(9, 85))
        self.assertEqual(report["remaining"], amount(1, 5))
        self.assertEqual(report["reserved"], amount(0, 0))
        events = report["events"]
        self.assertEqual([(e["action"], e["job"]) for e in events], [
            ("reserve", "A"), ("reserve", "B"), ("settle", "A"), ("reassign", "D"),
            ("settle", "B"), ("settle", "D"), ("reassign", "E"), ("settle", "E")])
        previous = amount(10, 90)
        for event in events:
            self.assertTrue(event["reason"])
            self.assertEqual(event["before"], previous)
            previous = event["after"]
            self.assertTrue(all(v >= 0 for v in previous.values()))
        self.assertEqual(previous, report["remaining"])

    def test_unknown_holds_full_reservation_and_other_jobs_continue(self):
        execute = Mock(side_effect=[outcome("r1", "unknown", 1, 3), outcome("r2", "blocked"),
                                    outcome("r3", "accepted", 0, 2)])
        report = allocate([job("A", 8, 20), job("B", 2, 5), job("C", 3, 2), job("D", 0, 2)],
                          amount(10, 25), execute)
        self.assertEqual(report["waiting"], ["C"])
        self.assertEqual(report["remaining"], amount(2, 3))
        self.assertEqual(report["reserved"], amount(8, 20))
        self.assertEqual(report["spent"], amount(0, 2))
        self.assertEqual(execute.call_count, 3)
        hold, = [e for e in report["events"] if e["action"] == "hold"]
        self.assertEqual(hold["before"], hold["after"])
        self.assertEqual(hold["receipt"], "r1")

    def test_exact_fractional_budget_and_zero_cost_do_not_repeat(self):
        execute = Mock(side_effect=[outcome("r1", "accepted", .1), outcome("r2", "accepted", .2),
                                    outcome("r3", "blocked")])
        jobs = [job("A", .1, 0), job("B", .2, 0), job("C", 0, 0)]
        report = allocate(jobs, amount(.3, 0), execute)
        self.assertEqual(report["spent"], amount(.3, 0))
        self.assertEqual(report["remaining"], amount(0, 0))
        self.assertEqual(report["waiting"], [])
        self.assertEqual(execute.call_count, 3)

    def test_held_missing_proof_and_unaffordable_work_cannot_run(self):
        jobs = [job("A", 0, 0, status="Held"), job("B", 0, 0, proof=""),
                job("C", 0, 0, status="Prepared"), job("D", 0, 5)]
        execute = Mock()
        self.assertEqual(allocate(jobs, amount(5, 4), execute)["waiting"], ["D"])
        execute.assert_not_called()

    def test_bad_plan_never_starts(self):
        execute = Mock()
        for row in [job("A", 0, 0), job("B", float("inf"), 0), job("B", True, 1),
                    job("B", 0, -1), job("B", 0, .5), job("B", 1e-50, 0)]:
            with self.subTest(row=row), self.assertRaises(Stop):
                allocate([job("A", 0, 0), row], amount(4, 5), execute)
        execute.assert_not_called()

    def test_invalid_or_repeated_result_cannot_release_more_capacity(self):
        jobs = [job(key, 2, 5) for key in "ABC"]
        for bad in [None, outcome("ok", "accepted"), outcome("r", "unavailable"),
                    outcome("r", "blocked", 3), outcome("r", "unknown", 0, 6),
                    outcome("r", "blocked", float("nan")), outcome(" ", "accepted"),
                    RuntimeError("private detail")]:
            execute = Mock(side_effect=[outcome("ok", "blocked"), bad])
            with self.subTest(bad=bad), self.assertRaises(Stop) as stop:
                allocate(jobs, amount(2, 5), execute)
            self.assertNotIn("private detail", str(stop.exception))
            self.assertEqual(execute.call_count, 2)
