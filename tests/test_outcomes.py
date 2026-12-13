"""Synthetic cohorts for the channel-independent acquisition reader."""
from datetime import datetime, timedelta, timezone
import unittest

from icarus.evidence import Stop
from icarus.outcomes import summarize


def when(hour):
    dt = datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(hours=hour)
    return dt.isoformat().replace("+00:00", "Z")


def event(kind, hour, visitor="v-1", session="s1", job="A"):
    return dict(event=kind, at=when(hour), visitor=visitor, session=session, job=job)


def sequence(visitor="v-1", offset=0):
    return [event("visit", offset, visitor), event("start", offset+1, visitor),
            event("continue", offset+2, visitor), event("return", offset+25, visitor, "s2")]


class Outcomes(unittest.TestCase):
    def counts(self, rows, now=50):
        result = summarize(rows, "A", when(now))
        self.assertEqual(set(result), {"visits", "starts", "continued", "returned",
                                       "matured", "matured_returned", "recommendation"})
        self.assertTrue(result["recommendation"])
        return tuple(result[k] for k in ("visits", "starts", "continued", "returned",
                                         "matured", "matured_returned"))

    def test_order_reload_and_job_scope(self):
        first = sequence()
        rows = first * 2 + [event("return", 28, session="s3"), event("visit", 29, session="s3")]
        rows.extend(dict(row, job="B", visitor="other") for row in sequence())
        rows.extend([event("visit", 0, "alias"), event("start", 1, "alias", job="B"),
                     event("continue", 2, "alias"), event("return", 30, "alias", "s2")])
        self.assertEqual(self.counts(rows[::-1]), (2, 1, 1, 1, 1, 1))
        self.assertNotIn("alias", str(summarize(rows, "A", when(50))))

    def test_cohort_clock_and_incomplete_denominator(self):
        rows = sequence() + sequence("visitor-2", 10) + sequence("visitor-3")[:2]
        self.assertEqual(self.counts(rows, 48), (3, 3, 2, 2, 0, 0))
        self.assertEqual(self.counts(rows, 49), (3, 3, 2, 2, 2, 1))
        self.assertEqual(self.counts(rows, 59), (3, 3, 2, 2, 3, 2))
        self.assertIn("remaining 1", summarize(rows, "A", when(49))["recommendation"])

    def test_order_and_session_are_required(self):
        visit, start, more, back = sequence()
        for rows, expected in [
            ([start, more, back], (0, 0, 0, 0)),
            ([visit, dict(start, at=when(-1)), more, back], (1, 0, 0, 0)),
            ([visit, event("visit", 0.5, session="other"), dict(start, session="other")], (1, 0, 0, 0)),
            ([visit, start, dict(more, at=when(1)), back], (1, 1, 0, 0)),
            ([visit, start, dict(more, session="other"), back], (1, 1, 0, 0)),
            ([visit, start, dict(more, at=when(26)), back], (1, 1, 1, 0)),
            ([visit, start, more, dict(back, session="s1")], (1, 1, 1, 0)),
            ([dict(visit, at=start["at"]), start, more, back], (1, 1, 1, 1)),
        ]:
            with self.subTest(rows=rows):
                self.assertEqual(self.counts(rows)[:4], expected)

    def test_inclusive_window_and_offsets(self):
        for at, count in [("2026-01-02T00:59:59.999999Z", 0), ("2026-01-02T06:30:00+05:30", 1),
                          ("2026-01-03T01:00:00Z", 1), ("2026-01-03T01:00:00.000001Z", 0)]:
            rows = sequence()
            rows[-1]["at"] = at
            with self.subTest(at=at):
                self.assertEqual(self.counts(rows)[3], count)

    def test_bad_input_never_becomes_a_zero_result(self):
        row = event("visit", 0)
        for rows in [None, {}, [None], [{}], [dict(row, extra="extra")], [dict(row, at=0)],
                     [dict(row, event="click")], [dict(row, session=" ")], [dict(row, job=None)],
                     [dict(row, visitor="name@example.invalid")], [dict(row, at="2026-01-01T13:00")],
                     [dict(row, at="2026-02-30T00:00Z")], [event("start", 51)],
                     [row, dict(row, session="ambiguous")]]:
            with self.subTest(rows=rows), self.assertRaises(Stop):
                self.counts(rows)
        for job, at in [("", when(50)), ("A", None), ("A", "2026-01-01"), (True, when(50))]:
            with self.subTest(job=job, at=at), self.assertRaises(Stop):
                summarize([row], job, at)

    def test_low_reach_and_incomplete_followup(self):
        for rows, t, phrase in [([], 1, "No tagged visits"), ([event("visit", 0)], 1, "Limited reach"),
                                (sequence()[:2], 20, "Wait"), (sequence()[:2], 50, "second action"),
                                (sequence()[:3], 50, "session matching"),
                                (sequence(), 50, "Incremental growth remains unknown")]:
            self.assertIn(phrase, summarize(rows, "A", when(t))["recommendation"])

    def test_week_window_counts_both_bounds_and_waits_for_maturity(self):
        rows = []
        for who, delay in [("early", 23.99), ("first", 24), ("middle", 112),
                           ("last", 168), ("late", 168.01)]:
            rows.extend(sequence(who)[:2])
            rows.append(event("return", 1 + delay, who, "other"))
        opts = dict(min_hours=24, max_hours=168, require_continue=False)
        partial = summarize([r for r in rows if r["at"] <= when(168)], "A", when(168), **opts)
        self.assertEqual((partial["matured"], partial["returned"], partial["matured_returned"]),
                         (0, 2, 0))
        self.assertIn("Wait", partial["recommendation"])
        full = summarize(rows, "A", when(170), **opts)
        self.assertEqual((full["matured"], full["continued"], full["returned"],
                          full["matured_returned"]), (5, 0, 3, 3))
        self.assertNotIn("second action", full["recommendation"])
        self.assertIn("168", full["recommendation"])
        self.assertEqual(summarize(rows, "A", when(170), max_hours=168)["returned"], 0)

    def test_optional_continuation_still_requires_deliberate_later_session(self):
        visit, start, more, back = sequence()
        for extra, count in [
            ([dict(back, event="visit")], 0),
            ([dict(back, at=start["at"])], 0),
            ([dict(back, session=start["session"])], 0),
            ([dict(back, at=when(1.1))], 1),
            ([dict(more, at=when(30)), back], 1),
        ]:
            with self.subTest(extra=extra):
                cohort = summarize([visit, start, *extra], "A", when(55),
                                   min_hours=0, require_continue=False)
                self.assertEqual(cohort["returned"], count)

    def test_inconsistent_windows_and_flags_rejected(self):
        for low, high, flag in [(0, 0, True), (7, 4, False), (-1, 48, False), (0, 8761, True),
                                (0.0, 3, True), (False, 8, False), (0, True, True), (1, 5.0, True),
                                (1, 2, 0), (0, 1, "false")]:
            with self.subTest(low=low, high=high, flag=flag), self.assertRaises(Stop):
                summarize([], "A", when(50), min_hours=low, max_hours=high, require_continue=flag)
        self.assertEqual(summarize([], "A", when(50), min_hours=0, max_hours=8760)["visits"], 0)
