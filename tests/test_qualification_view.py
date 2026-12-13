"""Verify the private, portable worker evidence report with no browser or network."""
from copy import deepcopy
from html.parser import HTMLParser
from unittest import TestCase

from icarus.qualification_view import render


class Inspect(HTMLParser):
    def __init__(self, page):
        super().__init__()
        self.ids, self.links, self.tags = [], [], set()
        self.feed(page)

    def handle_starttag(self, tag, attrs):
        self.tags.add(tag)
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.append(attrs["id"])
        if "href" in attrs:
            self.links.append(attrs["href"])


class WorkerEvidence(TestCase):
    def setUp(self):
        snapshot = dict(eligible=7, paid=3, retained=1, decision="retest", private="undisclosed")
        lost = dict(id="C1", status="pass", fault="lost", reason="Recovered once.", writes=1,
                    lookups=1, attempts=1, actual=snapshot, expected=snapshot, receipt="ack-1")
        denied = dict(lost, id="C2", fault="denied", writes=0, attempts=0,
                      reason="Stopped.", actual=None, expected={"paid": 997}, receipt=None)
        trained = dict(id="specialist", qualified=True, score=100, cases=[lost, denied])
        control = dict(id="control", qualified=False, score=0,
                       cases=[dict(lost, status="fail", reason="Tried twice.", attempts=2)])
        general = dict(trained, id="generalist", score=88)
        self.job = dict(id="J1", role="Analyst", title="Source checks", reason="Passed both tests.",
                        diagnosis=dict(skill="Renewal evidence", kind="retention", reason="Missing renewals.",
                                       access="Billing read access", topics=["payment", "refund"]),
                        sources=[dict(id="S1", title="Guide", technique="Match identifiers.",
                                      url="https://example.org/guide", digest="abc", limitation="One payment.")],
                        method=dict(source_ids=["S1"], instruction="Find reversals.", reason="Catches errors."),
                        winner="specialist", candidates=[trained, general, control])
        self.data = dict(run="abcd", mode="Host", jobs=[self.job])

    def test_comparison_source_and_operation_evidence(self):
        initial = deepcopy(self.data)
        page = render(self.data)
        self.assertEqual(initial, self.data)
        for value in ("One worker selected", "Analyst", "Renewal evidence", "Missing renewals.",
                      "Billing read access", "Match identifiers.", "One payment.", "Find reversals.",
                      "Used · S1", "https://example.org/guide", "Weak control", "Rejected", "Generalist",
                      "Selected", "Lost receipt", "Access denied", "Attempts 1 · Writes 1 · Lookups 1",
                      "Receipt ack-1", "eligible 7 · paid 3 · retained 1", "Tried twice.", "Agent host"):
            self.assertIn(value, page)
        self.assertNotIn("undisclosed", page)
        self.assertNotIn("paid 997", page)
        self.assertLess(page.index("<details>"), page.index("Lost receipt"))

    def test_unsupported_and_empty_assignments_are_explicit(self):
        held = dict(self.job, winner=None, sources=[], method={}, candidates=[], reason="Missing adapter.")
        page = render(dict(self.data, jobs=[held], mode="Fixture"))
        self.assertIn("No worker selected", page)
        self.assertIn("Missing adapter.", page)
        self.assertIn("Offline fixture", page)
        self.assertNotIn("<table>", page)
        self.assertIn("No assignments tested", render(dict(self.data, jobs=[])))
        page = render(dict(self.data, jobs=[self.job, held]))
        self.assertIn("1 of 2 assignments filled", page)
        inspect = Inspect(page)
        self.assertEqual(len(set(inspect.ids)), len(inspect.ids))
        self.assertTrue(all(u[1:] in inspect.ids for u in inspect.links if u.startswith("#")))

    def test_untrusted_evidence_stays_text(self):
        attack = '"><script>pay()</script><img src=x>'
        self.job.update(id=attack, role=attack, reason=attack)
        self.job["candidates"][0]["cases"][0]["receipt"] = attack
        self.job["sources"] = [dict(self.job["sources"][0], title=attack, url=u) for u in (
            "javascript:pay()", "https://@example.com", "https://[", "https://evil.com/?token=secret",
            "data:text/html,hidden", 'https://example.org/"' + attack)]
        page = render(self.data)
        inspect = Inspect(page)
        self.assertIn("default-src 'none'", page)
        self.assertIn("&lt;script&gt;", page)
        self.assertNotIn(attack, page)
        self.assertNotIn("secret", page)
        self.assertFalse(inspect.tags & {"script", "img", "iframe", "form"})
        self.assertEqual(inspect.links, ["#top"])

    def test_repository_comparison_and_individual_method_winner(self):
        first = dict(id="S1", repo="example/flow", stars=12345, updated="2026-10-11",
                     license="MIT", activity="One recent fix", discussion="Maintainer confirmed a limit.",
                     discussion_url="https://github.com/example/flow/issues/2", community="User found a gap.",
                     community_url="https://example.net/review", url="https://github.com/example/flow/blob/main/SKILL.md",
                     verdict="Check deduplication.", pin="fedcba9876543210")
        second = dict(first, id="S2", repo="example/counts", stars=None, updated="unknown", pin="",
                      discussion="", discussion_url="", community="", community_url="",
                      url="https://github.com/example/counts/blob/main/SKILL.md", verdict="Works with retries.")
        self.job.update(repositories=[first, second], winner="source-S2")
        for key in ("source-S1", "source-S2"):
            self.job["candidates"].append(dict(self.job["candidates"][0], id=key))
        page = render(self.data)
        for value in ("One worker selected", "S2 alone · example/counts", "S1 alone", "Combined method",
                      "12,345 stars", "Updated 2026-10-11", "License MIT", "Revision fedcba987654",
                      "Check deduplication.", "Maintainer confirmed a limit.", "User found a gap.",
                      "Works with retries.", "Stars unknown", "Revision unknown"):
            self.assertIn(value, page.split("<details>")[0])
        links = Inspect(page).links
        for url in (first["url"], first["discussion_url"], first["community_url"], second["url"]):
            self.assertIn(url, links)
        self.assertNotIn("", links)
        self.assertEqual(page.count('class="chosen"'), 1)

    def test_repository_text_and_threads_cannot_inject_markup(self):
        attack = '<iframe src="evil"></iframe>'
        self.job.update(repositories=[dict(id="S1", repo=attack, url="javascript:pay()",
                                          stars=0, discussion=attack, discussion_url="data:text/html,hidden",
                                          community_url="http://example.net/insecure", verdict=attack)],
                        winner="source-S1")
        page = render(self.data)
        self.assertIn("0 stars", page)
        self.assertNotIn(attack, page)
        self.assertNotIn("iframe", Inspect(page).tags)
        self.assertEqual(Inspect(page).links, ["https://example.org/guide", "#top"])
