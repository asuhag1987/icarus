"""Rehearsal evidence stays private, navigable and separate from actual results."""
from copy import deepcopy
from html.parser import HTMLParser
import unittest

from icarus.drill_view import render


class Tags(HTMLParser):
    def __init__(self, page):
        super().__init__()
        self.links, self.ids, self.tags = [], [], set()
        self.feed(page)

    def handle_starttag(self, tag, attrs):
        data = dict(attrs)
        self.tags.add(tag)
        if "href" in data:
            self.links.append(data["href"])
        if "id" in data:
            self.ids.append(data["id"])


class DrillView(unittest.TestCase):
    def setUp(self):
        limit = dict(cash=10, minutes=15)
        empty = dict(cash=0, minutes=0)
        settled = dict(job="J1", action="settle", reason="Access denied.", before=empty,
                       after=limit, status="blocked", actual=empty, receipt="blocked-01")
        move = dict(action="reassign", job="J2", before=limit, after=empty,
                    reason="J1 released its unused time.")
        self.data = dict(id="trial", summary="Switched assignments.", limits=limit, spent=empty,
                         reserved=limit, remaining=empty, waiting=["J3"], events=[settled, move],
                         jobs=[dict(id="J1", title="Primary", status="blocked", worker="Editor",
                                    method="generalist", skills=[], scores=dict(generalist=87),
                                    decision="Pause", next="Verify membership.", access="Editor account",
                                    asset="Unsent copy", private_notes="never include"),
                               dict(id="J2", title="Alternative", status="accepted",
                                    counts=dict(paid=4, retained=1, matured=3, horizon_days=30),
                                    cost_per_retained=None, decision="Wait", next="Observe one more.")],
                         checks=["No duplicate actions."])

    def test_report_exposes_decisions_reservations_and_subscription_windows(self):
        before = deepcopy(self.data)
        page = render(self.data)
        self.assertEqual(self.data, before)
        for marker in ("Simulated execution", "Capacity moved to J2", "Waiting for capacity · J3",
                       "Access denied.", "J1 released", "blocked-01", "Verify membership.",
                       "Editor account", "generalist 87", "Unsent copy", "No duplicate actions.",
                       "Paid</dt><dd>4", "Retained</dt><dd>1", "Full window</dt><dd>3", "30-day"):
            self.assertIn(marker, page)
        self.assertNotIn("never include", page)
        self.assertNotIn("Cost per retained", page)
        self.assertLess(page.index("Access denied."), page.index("J1 released"))
        self.data["jobs"][1]["cost_per_retained"] = 0
        self.assertIn("Cost per retained</dt><dd>$0", render(self.data))

    def test_malicious_text_in_job_decisions_and_receipts_is_inert(self):
        attack = '<img src=x><script>$headline</script>'
        self.data.update(id=attack, summary=attack, checks=[attack], waiting=[attack])
        self.data["jobs"][0].update(asset=attack, scores={attack: 70}, skills=[attack])
        self.data["events"][0]["receipt"] = attack
        self.data["events"][1]["job"] = attack
        page = render(self.data)
        tags = Tags(page)
        self.assertIn("default-src 'none'", page)
        self.assertNotIn(attack, page)
        self.assertIn("&lt;script&gt;$headline&lt;/script&gt;", page)
        self.assertFalse(tags.tags & {"script", "form", "img", "iframe", "link"})
        self.assertTrue(tags.links)
        self.assertTrue(all(link.startswith("#") and link[1:] in tags.ids for link in tags.links))

    def test_no_invented_results_when_all_actions_held(self):
        self.data.update(jobs=[dict(id="J1", title="First", status="held")], events=[], checks=[])
        page = render(self.data)
        self.assertIn("No capacity reassigned", page)
        self.assertIn("No checks recorded", page)
        self.assertNotIn("Retained", page)


if __name__ == "__main__":
    unittest.main()
