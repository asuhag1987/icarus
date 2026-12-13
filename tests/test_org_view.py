"""Portable report contracts. No browser runtime, accounts or internet required."""
from html.parser import HTMLParser
import unittest

from icarus.org_view import render


class Tags(HTMLParser):
    def __init__(self, page):
        super().__init__()
        self.by_tag = {}
        self.ids = []
        self.feed(page)

    def handle_starttag(self, tag, attrs):
        data = dict(attrs)
        self.by_tag.setdefault(tag, []).append(data)
        if "id" in data:
            self.ids.append(data["id"])


class Report(unittest.TestCase):
    def test_no_script_work_evidence_and_local_navigation(self):
        job = dict(id="x", title="Check the invitation", status="Prepared",
                   worker=dict(title="Copy editor", skills=["line edit"], sources=["https://example.org/b"]),
                   audition=dict(winner="trained", scores=dict(trained=86, generalist=70),
                                 reason="Clear next step.", trials=["private answer"]),
                   output=dict(asset="One\nTwo\nThree", steps=["Read it on mobile."], verify="Check length."),
                   next="Confirm the purpose.", review=dict(verdict="pass", reason="Brief met."),
                   source_ids=["S1"])
        page = render(dict(mode="ChatGPT", jobs=[job, dict(job, id="x")], created="2026-01-07T00:00:00Z",
                           sources=[dict(url="https://example.org/a", claim="Limited availability.")]))
        for value in ("Copy editor", "line edit", "One\nTwo\nThree", "Brief met.", "Confirm the purpose.",
                      "Read it on mobile.", "07 Jan 2026", "Check length.", "Limited availability."):
            self.assertIn(value, page)
        self.assertNotIn("private answer", page)
        tags = Tags(page)
        self.assertEqual(len(tags.ids), len(set(tags.ids)))
        self.assertNotIn("script", tags.by_tag)
        self.assertNotIn("form", tags.by_tag)
        self.assertIn("details", tags.by_tag)
        self.assertEqual(len(tags.by_tag["meter"]), 4)
        links = [a["href"] for a in tags.by_tag["a"]]
        for href in ("#job-1", "#job-2", "#source-1", "https://example.org/a", "https://example.org/b"):
            self.assertIn(href, links)
        for href in links:
            if href.startswith("#"):
                self.assertIn(href[1:], tags.ids)

    def test_simulation_partial_jobs_no_invented_values(self):
        state = dict(mode="Simulation", jobs=[{}, dict(status="Held", next="No access.")])
        page = render(state)
        self.assertIn("Simulated run", page)
        self.assertIn("No access.", page)
        self.assertNotIn("Exposures", page)
        self.assertNotIn("Returns", page)
        self.assertNotIn("$0", page)
        state["jobs"][0] = dict(status="Simulated", result=dict(starts=0, cost=0, returned=None))
        page = render(state)
        self.assertIn("Simulated outcome", page)
        self.assertIn("<dt>Starts</dt><dd>0</dd>", page)
        self.assertIn("<dt>Cost</dt><dd>$0</dd>", page)
        self.assertNotIn("Returns", page)
        self.assertIn("0 assignments", render({}))

    def test_untrusted_html_and_unsafe_urls_are_inert(self):
        attack = "</p><script>alert(1)</script><img src=x>$mode"
        job = dict(title=attack, next=attack, status=attack, output=dict(asset=attack),
                   worker=dict(sources=["data:text/plain,blocked", "https://x:y@example.com/p"]))
        page = render(dict(id=attack, goal=attack, mode=attack, jobs=[job],
                           sources=[dict(url=u, claim=attack) for u in
                                    ("javascript:alert(1)", "//bad.example", "http://[", "https://x/\na")]))
        tags = Tags(page)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", page)
        self.assertNotIn("script", tags.by_tag)
        self.assertNotIn("img", tags.by_tag)
        self.assertTrue(all(a["href"].startswith("#") for a in tags.by_tag["a"]))
        self.assertNotIn("blocked", page)
        self.assertNotIn("javascript:", page)


if __name__ == "__main__":
    unittest.main()
