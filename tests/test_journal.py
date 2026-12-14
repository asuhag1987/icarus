"""Public fixtures for the offline decision journal."""
from html.parser import HTMLParser
import unittest

from icarus.journal import render


class Tags(HTMLParser):
    def __init__(self, page):
        super().__init__()
        self.ids, self.links, self.tags = [], [], set()
        self.feed(page)

    def handle_starttag(self, tag, attrs):
        self.tags.add(tag)
        values = dict(attrs)
        if "id" in values:
            self.ids.append(values["id"])
        if tag == "a":
            self.links.append(values["href"])


class Journal(unittest.TestCase):
    def test_stop_preserves_prior_work_and_simulated_observation(self):
        attempt = dict(action="attempt", audience="New participants", asset="Line 1\nLine 2",
                       route="First opening", path="One step", access="Approval required",
                       signal="Arrivals", evidence=["R1"])
        state = dict(limits=dict(minutes=90, cash=4), remaining=dict(minutes=15, cash=0),
                     sources=[dict(id="R1", claim="Terms apply.", url="https://example.org/terms")],
                     history=[dict(move=attempt, review=dict(approved=True, reason="Ready for review."),
                                   observation=dict(status="blocked", detail="Permission denied.")),
                              dict(move=dict(action="stop", title="Pause", reason="No eligible route."))])
        page = render(state)
        for part in ("Private simulation", "Latest decision · Stop", "15 min · $0", "90 min · $4",
                     "New participants", "First opening", "One step", "Approval required", "Arrivals",
                     "Simulated outcome · blocked", "Permission denied.", "Ready for review."):
            self.assertIn(part, page)
        self.assertLess(page.index("No eligible route."), page.index("Line 1\nLine 2"))
        self.assertEqual(page.count("Line 1\nLine 2"), 1)
        tags = Tags(page)
        self.assertIn("https://example.org/terms", tags.links)
        self.assertIn("#source-1", tags.links)
        self.assertEqual(len(tags.ids), len(set(tags.ids)))
        for link in tags.links:
            if link.startswith("#"):
                self.assertIn(link[1:], tags.ids)

    def test_rejected_or_unreviewed_drafts_never_featured(self):
        entry = dict(move=dict(action="attempt", asset="Hold this draft."))
        for review in (None, dict(approved="true"), dict(approved=False, reason="Missing access.")):
            page = render(dict(history=[dict(entry, review=review)]))
            self.assertIn("Hold this draft.", page)
            self.assertNotIn('id="work"', page)
            self.assertNotIn("Simulated outcome", page)
            self.assertNotIn("Approved for rehearsal", page)
        self.assertIn("Rejected draft", page)
        self.assertIn("Missing access.", page)

    def test_reviewed_excerpt_and_rejected_stop(self):
        history = [dict(move=dict(action="research"), added=["S2"]),
                   dict(move=dict(action="attempt", asset="Background\nInvitation text\nNext step"),
                        review=dict(approved=True, invitation="Invitation text"),
                        observation=dict(status="unknown", detail="Still waiting.")),
                   dict(move=dict(action="stop", access="Pending permission"),
                        review=dict(approved=False, reason="Another opening remains."))]
        page = render(dict(history=history, sources=[dict(id="S2", claim="Additional evidence.")]))
        self.assertIn("New evidence", page)
        self.assertIn("#source-1", Tags(page).links)
        self.assertIn("Latest decision · Stop rejected", page)
        self.assertIn("Full limit held", page)
        self.assertIn('<p class="asset">Invitation text</p>', page)
        self.assertIn("Background\nInvitation text\nNext step", page)
        history[1]["review"]["invitation"] = "An invented quote."
        self.assertNotIn("An invented quote.", render(dict(history=history)))

    def test_consultation_keeps_method_sources_separate(self):
        source = dict(id="S1", title="Field notes", selected=True, technique="Observe.",
                      limitation="One case.", verdict="Useful technique.")
        expert = dict(role="Reviewer", finding="Unclear terms.", challenge=True, work="Revision",
                      evidence=[source], instruction="Check first.", source_ids=["R1"])
        step = dict(move=dict(action="consult", assignment=dict(question="Where?", learn=True)),
                    expert=expert)
        page = render(dict(history=[step], sources=[dict(id="R1", claim="Original evidence.")]))
        for part in ("Where?", "Challenge · Reviewer", "Unclear terms.", "Revision", "Field notes",
                     "Check first.", "One case.", "Useful technique.", "Original evidence."):
            self.assertIn(part, page)
        self.assertIn("#source-1", Tags(page).links)
        self.assertIn("source-1-1", Tags(page).ids)

    def test_empty_and_partial_records_do_not_invent_resources_or_outcomes(self):
        for state in ({}, dict(history=[None, {}, dict(move=None)], sources=[None], remaining=None)):
            page = render(state)
            self.assertIn("<title>Icarus · Growth team</title>", page)
            self.assertNotIn("$0", page)
            self.assertNotIn("Simulated outcome", page)
            self.assertNotIn("None", page)
        pending = dict(cap=dict(minutes=5, cash=1.5), binding="opaque")
        page = render(dict(status="Awaiting observation", pending=pending))
        self.assertIn("Held for pending attempt", page)
        self.assertIn("5 min · $1.50", page)
        self.assertNotIn("opaque", page)
        self.assertNotIn("Simulated outcome", page)

    def test_untrusted_fields_are_inert_and_unrelated_state_is_private(self):
        attack = '</summary><script>alert("x")</script><img src=x>'
        urls = ["javascript:alert(1)", "//bad.example", "http://[", "https://a:b@example.org",
                "https://example.org/?token=secret", 'https://example.org/"onload="x']
        step = dict(move=dict(action="research", title=attack, reason=attack, evidence=[attack]),
                    expert=dict(role=attack, work=attack, evidence=[dict(title=attack, url=urls[0])]))
        page = render(dict(goal=attack, status=attack, history=[step], token="private-value",
                           sources=[dict(id=attack, claim=attack, url=u) for u in urls]))
        tags = Tags(page)
        self.assertIn("&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt;", page)
        self.assertIn("details", tags.tags)
        self.assertFalse(tags.tags & {"script", "img", "form", "link", "iframe"})
        self.assertTrue(all(href.startswith("#") for href in tags.links))
        self.assertNotIn("secret", page)
        self.assertNotIn("private-value", page)
