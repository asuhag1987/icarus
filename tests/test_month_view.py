"""Offline founder report checks. All figures are synthetic."""
import unittest
from copy import deepcopy
from html.parser import HTMLParser

from icarus.commitments import totals
from icarus.month_view import render


class Page(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.tags, self.links, self.ids = set(), [], set()
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        self.tags.add(tag)
        for key, value in attrs:
            if key == "href":
                self.links.append(value)
            if key == "id":
                self.ids.add(value)


class MonthView(unittest.TestCase):
    def setUp(self):
        source = dict(id="S1", url="https://example.org/?a=1&b=2", market="Test area",
                      published="Unknown", claim="Reported reach")
        search = dict(decision="investigate", reason="Check assumptions",
                      questions=["How long did it take?"], added=["S1"])
        self.state = dict(goal="Objective", limits=dict(cash=1250, hours=None), sources=[source],
                          gaps="Unknown costs", status="Awaiting reply", agenda=[search], history=[])
        self.test = dict(name="First test", audience="Group A", execution="First operation",
                         timing="Week one", why="Quick answer", sources=["S1"], first_usd=100,
                         later_usd=30.25, hours=3.5, economics="Cost per action", release="Above six",
                         stop="Below two")
        self.plan = dict(recommendation="Try A", reasoning="Least costly", experiments=[self.test],
                         resources=[dict(need="Access", owner="Partner", when="Before launch",
                                         alternative="Reduce scope")], risks="Small sample",
                         alternatives="Consider B", learning="Check response", reinvestment="If repeated")
        self.review = dict(approved=True, reason="Plausible", objection="Delay", change="Verify access")

    def draft(self):
        ids = [s["id"] for s in self.state["sources"]]
        return dict(plan=self.plan, totals=totals(self.plan, self.state["limits"], ids))

    def test_research_only_and_hold(self):
        self.state.update(history=[], agenda=[], sources=[], limits=dict(cash=None, hours=0))
        page = render(self.state)
        for text in ("Awaiting a proposal", "No external evidence", "No cap supplied", "0 h"):
            self.assertIn(text, page)
        self.state.update(status="Held", agenda=[dict(decision="hold", reason="Missing facts",
                                                      questions=[], added=[])])
        page = render(self.state)
        self.assertIn("Planning on hold", page)
        self.assertIn("Missing facts", page)
        self.assertNotIn("Proposed experiments", page)

    def test_failed_checks_do_not_reuse_earlier_details(self):
        old = dict(self.draft(), review=dict(self.review, approved=False))
        rejected = dict(plan={"recommendation": "Unusable"}, totals={},
                        review=dict(self.review, approved=False, reason="Over limit"))
        self.state.update(status="Needs revision", history=[old, rejected])
        page = render(self.state)
        self.assertIn("Over limit", page)
        self.assertIn("Failed basic checks", page)
        for text in ("Unusable", "First operation", "Above six", "Reduce scope", 'class="budget"'):
            self.assertNotIn(text, page)

    def test_pending_and_disputed_draft_put_review_first(self):
        draft = self.draft()
        self.state["history"].append(draft)
        self.assertIn("Independent review pending", render(self.state))
        draft["review"] = dict(self.review, approved=False)
        self.state["status"] = "Needs revision"
        page = render(self.state)
        self.assertIn("Hold this draft", page)
        self.assertLess(page.index("Delay"), page.index("First operation"))

    def test_changed_amounts_in_a_saved_plan_hide_the_proposal(self):
        self.state.update(status="Reviewed plan", history=[dict(self.draft(), review=self.review)])
        for changed in (90, 3000):
            self.test["first_usd"] = changed
            page = render(self.state)
            self.assertIn("Failed basic checks", page)
            self.assertNotIn("Reviewed plan", page)
            self.assertNotIn("First operation", page)

    def test_current_plan_review_changes_and_research_links(self):
        old = deepcopy(self.draft())
        old["review"] = dict(self.review, approved=False, objection="Past concern")
        old["plan"]["recommendation"] = "First approach"
        old["plan"]["experiments"][0]["execution"] = "Obsolete operation"
        self.test["first_usd"] = 90
        self.state.update(status="Reviewed plan", history=[old, dict(self.draft(), review=self.review)])
        before = deepcopy(self.state)
        page = render(self.state)
        self.assertEqual(before, self.state)
        self.assertNotIn("Hold this draft", page)
        self.assertNotIn("Obsolete operation", page)
        for text in ("Planning only", "No spending or outreach is authorized", "Try A", "Least costly",
                     "$90", "$30.25", "$120.25", "$1,129.75", "$1,250", "3.5 h", "First operation",
                     "Group A", "Week one", "Quick answer", "Cost per action", "Above six", "Below two",
                     "Partner", "Before launch", "Reduce scope", "Small sample", "Consider B",
                     "Check response", "If repeated", "Delay", "Verify access", "First approach", "$100",
                     "Past concern", "How long did it take?", "Check assumptions", "Unknown costs",
                     "Reported reach"):
            self.assertIn(text, page)
        tags = Page(page)
        self.assertEqual(tags.links.count("#source-0"), 2)
        self.assertIn(self.state["sources"][0]["url"], tags.links)
        self.assertTrue(all(link[1:] in tags.ids for link in tags.links if link.startswith("#")))

    def test_unknown_and_zero_are_different(self):
        self.test.update(sources=[], first_usd=0, later_usd=0)
        self.plan["resources"] = []
        for cap, expected in ((None, "No cap"), (0, "$0")):
            self.state["limits"]["cash"] = cap
            self.state.update(status="Reviewed plan", history=[dict(self.draft(), review=self.review)])
            page = render(self.state)
            self.assertIn("Unused at maximum<b>" + expected, page)
            self.assertIn("No linked evidence", page)
            self.assertIn("No additional resources", page)

    def test_escaped_agenda_review_proposal_and_sources(self):
        attack = '"><script>alert(1)</script><img src=x>'
        self.state.update(goal=attack, gaps=attack)
        self.state["agenda"][0].update(reason=attack, questions=[attack], added=[attack])
        self.state["sources"][0].update(url="javascript:alert(1)", id=attack, claim=attack)
        self.test.update(name=attack, sources=[attack], execution=attack)
        self.plan["resources"][0]["need"] = attack
        self.state["history"].append(dict(self.draft(), review=dict(self.review, objection=attack)))
        page = render(self.state)
        tags = Page(page)
        self.assertNotIn(attack, page)
        self.assertIn("&lt;script&gt;", page)
        self.assertIn("default-src 'none'", page)
        self.assertFalse(tags.tags & {"script", "form", "img", "iframe", "link"})
        self.assertTrue(all(link.startswith("#") for link in tags.links))
