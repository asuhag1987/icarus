import unittest

from icarus import work
from icarus.evidence import Stop, encode
from icarus.free import visibility as v
from icarus.free.common import search
from icarus.session import Pending


# Labeled visible prose only. Upstream comparison instructions in docs/free-visibility.md.
CASES = [
    ("Arc", "March through the steps.", False),
    ("Arc", "See https://arc.example/plan", False),
    ("Arc", "[Arc](https://arc.example/plan)", True),
    ("Café", "Cafe or cafeteria?", False),
    ("Café", "Try CAFE\u0301 with a friend.", True),
    ("Tour Desk", "Try Tour\nDesk.", True),
    ("Tour Desk", "Use Tour DeskPro.", False),
    ("C++", "Use C for this.", False),
    ("C++", "Learn C++.", True),
    ("Green Owl", "See https://docs.example/green-owl", False),
    ("Mint", "Compare unrelated.example/minting.", False),
    ("Mint", "Look at www.mint.example", False),
]


class Visibility(unittest.TestCase):
    def test_visible_mentions(self):
        scores = [0, 0, 0]
        for brand, answer, expected in CASES:
            votes = (brand.casefold() in answer.casefold(),
                     bool(search([answer], brand, phrase=True)), v._mentions(answer, [brand]))
            for i, vote in enumerate(votes):
                scores[i] += vote == expected
            self.assertEqual(votes[2], expected)
        self.assertGreater(scores[2], max(scores[:2]))

    def test_address_is_not_visible_prose(self):
        self.assertFalse(v._mentions("Reef.example/try and reef@abacus.example", ["Reef"]))
        self.assertTrue(v._mentions("Reef. Try the tool at reef.example.", ["Reef"]))

    def test_direct_work_uses_reviewed_evidence_only(self):
        data = v.demo()
        entries = data["captures"][0]["results"]
        entries[0]["answer"] += " Do not send this raw sentence."
        entries[2]["error"] = "Do not send this error either."
        result = v.run(data)
        report = result["report"]
        self.assertEqual([report[k] for k in ("answered", "failed")], [2,1])
        self.assertEqual([report[k]["yes"] for k in ("mention","cited")], [1,2])
        calls = []
        def ask(**req):
            calls.append(req["payload"])
            raise Pending()
        self.assertEqual(work.run_jobs(work.prepare(result["brief"]), "2026-12-01", ask), [None])
        self.assertTrue(calls)
        for payload in calls:
            self.assertIn("wrong 1", payload["gaps"])
            self.assertIn("unrelated 1", payload["gaps"])
            self.assertIn("requires a login", encode(payload))
            self.assertNotIn("Do not send", encode(payload))
        self.assertNotIn("Do not send", encode(result))

    def test_wrong_host_censored_unknown_and_failed(self):
        data = v.demo()
        entries = data["captures"][0]["results"]
        entries[0].update(sources=["https://tilefinch.example.other.example/a",
                                   "https://example.org/?name=tilefinch.example"])
        entries[1].update(answer="Ask the shop…", sources=[], sourceCount=26, review={})
        entries.append(dict(engine="Sample D", status="ok", answer="Ask the shop."))
        report = v.run(data)["report"]
        self.assertEqual(report["cited"], dict(yes=0, known=1, unknown=2))
        self.assertEqual(report["mention"], dict(yes=1, known=2, unknown=1))
        entries[:] = [entries[2]]
        self.assertIsNone(v.run(data)["brief"])

    def test_no_double_count_or_invented_evidence(self):
        for change in (dict(review=dict(claim="wrong",quote="invented")),
                       dict(review=dict(citation="absent")),dict(sources=["https://u:p@x.example"]),
                       dict(engine=" sample  b "), dict(sourceCount=0)):
            data = v.demo()
            data["captures"][0]["results"][0].update(change)
            with self.assertRaises(Stop):
                v.run(data)
