"""Cross-check hidden exam keys with the independent subscription importer."""
from datetime import datetime, timedelta, timezone
from unittest import TestCase

from icarus.evidence import Stop, encode
from icarus.lab_cases import _answer, brief, exams
from icarus.subscribers import summarize


KINDS = ("funnel", "attribution", "retention")


def projected_report(kind, snapshot):
    """Convert the acquisition log to a verified one-subscription ledger per person."""
    def at(day):
        return (datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(days=day)).isoformat()

    entrants, starts, payments = {}, {}, {}
    events = sorted({(int(day), person, name)
                     for person, day, name in (e.split() for e in snapshot["events"])})
    for day, person, name in events:
        if kind == "attribution" and name in ("east", "west"):
            entrants.setdefault(person, day if name == snapshot["target"] else None)
        if kind == "retention" and name == "join":
            entrants.setdefault(person, day)
        if kind == "funnel":
            if name == "visit":
                entrants.setdefault(person, day)
            if name == "start" and person in entrants and day > entrants[person]:
                starts.setdefault(person, day)
        if name == "pay":
            payments.setdefault(person, day)

    rows = []
    for person, day in entrants.items():
        if day is None or (kind == "funnel" and person not in starts):
            continue

        def push(event, when):
            rows.append(dict(job="sample", visitor=person, session="test", event=event, at=at(when)))

        active = starts.get(person,day)
        push("visit",day)
        push("start",active)
        payment = payments.get(person)
        if payment is not None and payment > active and payment-day <= snapshot["pay_days"]:
            push("subscribe",payment)
            for when, alias, name in events:
                if alias == person and name in ("renew","refund","cancel"):
                    push(name,when)

    data = summarize(rows,"sample",at(snapshot["as_of"]),horizon_days=snapshot["horizon_days"])
    decision = "retest" if data["retained"] else "rework"
    if data["paid"] > data["matured"]:
        decision = "hold"
    return dict(eligible=data["arrivals"], paid=data["paid"], retained=data["retained"],
                decision=decision)


class Cases(TestCase):
    def test_connector_contract_and_independent_billing_counts(self):
        for kind in KINDS:
            for seed in range(40):
                cases = exams(kind,seed)
                self.assertEqual(len({c["id"] for c in cases}),5)
                self.assertCountEqual([c["fault"] for c in cases],
                                      ["none","none","lost","unknown","denied"])
                self.assertLess(len(encode([c["snapshot"] for c in cases])),4000)
                decisions = set()
                for case in cases:
                    self.assertEqual(set(case),{"id","fault","snapshot","expected"})
                    snapshot = case["snapshot"]
                    if case["fault"] == "denied":
                        self.assertEqual(snapshot,{})
                        self.assertEqual(case["expected"]["decision"],"hold")
                        continue
                    self.assertEqual(set(snapshot),{"events","pay_days","horizon_days","as_of"} |
                                     ({"target"} if kind=="attribution" else set()))
                    events = snapshot["events"]
                    self.assertLess(len(set(events)),len(events))
                    self.assertTrue(all(0 <= int(e.split()[1]) <= snapshot["as_of"] for e in events))
                    self.assertEqual(case["expected"],projected_report(kind,snapshot))
                    decisions.add(case["expected"]["decision"])
                self.assertEqual(decisions,{"hold","retest","rework"})

    def test_replay_variation_and_rules(self):
        for kind in KINDS:
            self.assertEqual(exams(kind,"retry"),exams(kind,"retry"))
            self.assertNotEqual(exams(kind,"retry"),exams(kind,"fresh"))
            self.assertGreater(len({encode([c["expected"] for c in exams(kind,n)])
                                    for n in range(12)}),5)
            self.assertIn("pay_days", brief(kind))
            self.assertIn("horizon_days", brief(kind))
        with self.assertRaises(Stop):
            exams("unknown",0)

    def test_false_credits_on_retry_reentry_and_late_refund(self):
        def answer(kind, text, **opts):
            return _answer(kind,dict(events=text.split("|"),pay_days=7,horizon_days=14,
                                     as_of=30,**opts))

        # Earlier out-of-order payment cannot be replaced by a later retry.
        invalid = answer("funnel","A 4 pay|A 2 visit|A 5 start|A 6 pay|A 8 renew")
        self.assertEqual(invalid,dict(eligible=1,paid=0,retained=0,decision="rework"))
        # The second valid acquisition source cannot steal another partner's sale.
        original = answer("attribution","A 1 invalid|A 2 west|A 3 east|A 4 pay|A 8 renew",target="east")
        self.assertEqual(original,dict(eligible=0,paid=0,retained=0,decision="rework"))
        # Renewal exactly 14 days from payment is eligible even 21 days after entry.
        base = "A 2 join|A 4 trial|A 9 pay|A 9 pay|A 23 renew"
        self.assertEqual(answer("retention",base+"|A 24 refund"),
                         dict(eligible=1,paid=1,retained=1,decision="retest"))
        self.assertEqual(answer("retention",base+"|A 23 refund"),
                         dict(eligible=1,paid=1,retained=0,decision="rework"))
