"""Founder reports distinguish directional estimates, review and observations."""
import unittest
from copy import deepcopy
from html.parser import HTMLParser

from icarus.decision_view import render
from icarus.economics import evaluate


class Tags(HTMLParser):
    def __init__(self, page):
        super().__init__()
        self.tags, self.ids, self.links = set(), set(), []
        self.feed(page)

    def handle_starttag(self, tag, attrs):
        self.tags.add(tag)
        fields = dict(attrs)
        if "href" in fields:
            self.links.append(fields["href"])
        if "id" in fields:
            self.ids.add(fields["id"])


class DecisionView(unittest.TestCase):
    def setUp(self):
        source = dict(id="S1", market="Test region", published="2025", claim="Reported reach",
                      url="https://example.org/?a=1&b=2")
        self.state = dict(goal="Test objective", limits=dict(cash=50, hours=None), sources=[source],
                          history=[], status="Awaiting reply", gaps="No matching cohort")
        first = dict(name="A", mechanism="First approach", evidence=["S1"], basis="20 × 20%",
                     uncertainty="Conversion unknown", repeat="Check second run", cash=10, hours=2,
                     first_hours=7, low=0, base=4, high=9, confidence="low")
        other = dict(first, name="B", cash=20, hours=5, base=0, first_hours=107)
        resource = dict(item="Time", amount="2 hours", purpose="Preparation", needed_by="Day one",
                        if_missing="Reduce scope")
        self.plan = dict(routes=[first, other], pick="A", fastest="A", efficient="A", fallback="B",
                         why="Higher return", switch="If cost doubles", resources=[resource],
                         steps=["Verify access"], encounter="First impression", path="Try it",
                         measure="Count distinct starts", scale="Expand above six", stop="Stop below two")
        self.draft = dict(plan=self.plan, rows=evaluate(self.plan, self.state["limits"]))
        self.review = dict(approved=True, reason="Sufficient support", objection="Low volume",
                           change="Check availability")

    def test_pending_research_and_missing_caps(self):
        self.state.update(sources=[], limits=dict(cash=None, hours=0))
        page = render(self.state)
        for text in ("Awaiting a proposal", "No external evidence", "Cash limit</b> No cap supplied", "0 h"):
            self.assertIn(text, page)
        self.assertNotIn("Route comparison", page)
        self.state["status"] = "Insufficient evidence"
        self.assertIn("More evidence needed", render(self.state))

    def test_blocked_drafts_and_pending_review(self):
        invalid = dict(plan={}, rows=[], review=dict(self.review, approved=False, reason="Invalid choice"))
        self.state["history"].append(invalid)
        page = render(self.state)
        self.assertIn("Failed basic checks", page)
        self.assertIn("Invalid choice", page)
        self.assertNotIn("Proposed test", page)
        self.state["history"].append(self.draft)
        self.assertIn("Independent review pending", render(self.state))
        self.draft["review"] = dict(self.review, approved=False)
        self.state["status"] = "Needs revision"
        page = render(self.state)
        self.assertIn("Hold this draft", page)
        self.assertLess(page.index("Low volume"), page.index("Route comparison"))

    def test_latest_comparison_and_all_challenges(self):
        old = deepcopy(self.draft)
        old["review"] = dict(self.review, approved=False, objection="Unsupported reach")
        old["plan"]["why"] = "Stale justification"
        self.state.update(status="Reviewed plan", history=[old, dict(self.draft, review=self.review)])
        before = deepcopy(self.state)
        page = render(self.state)
        self.assertEqual(before, self.state)
        for text in ("Planning only", "7-day base estimate", "Limits unknown", "Team time limit</b> No cap supplied",
                     "0 / 4 / 9", "7 h", "$2.5", "10 total starts", "8 total starts", "Unlikely",
                     "20 × 20%", "Low volume", "Unsupported reach", "Higher return", "Verify access",
                     "Reduce scope", "First impression", "Try it", "Count distinct starts", "If cost doubles",
                     "Expand above six", "Stop below two", "Reported reach", "No matching cohort"):
            self.assertIn(text, page)
        for text in ("Stale justification", "Hold this draft", "107 h"):
            self.assertNotIn(text, page)
        tags = Tags(page)
        self.assertIn(self.state["sources"][0]["url"], tags.links)
        self.assertTrue(all(link[1:] in tags.ids for link in tags.links if link.startswith("#")))

    def test_no_active_content_from_sources_or_proposals(self):
        attack = '"><script>alert(1)</script><img src=x>'
        self.state.update(goal=attack, history=[dict(self.draft, review=dict(self.review, reason=attack))])
        self.state["sources"][0].update(url="javascript:alert(1)", claim=attack, id=attack)
        self.plan["routes"][0].update(evidence=[attack], basis=attack)
        self.plan["resources"][0]["item"] = attack
        self.plan["steps"] = [attack]
        page = render(self.state)
        tags = Tags(page)
        self.assertNotIn(attack, page)
        self.assertIn("&lt;script&gt;", page)
        self.assertIn("default-src 'none'", page)
        self.assertFalse(tags.tags & {"script", "form", "img", "iframe", "link"})
        self.assertTrue(all(link.startswith("#") for link in tags.links))
