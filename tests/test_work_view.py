"""Specialist outputs should remain selectable and private in the offline report."""
from html.parser import HTMLParser
from unittest import TestCase

from icarus.work_view import render


class Page(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.tags, self.links, self.ids = [], [], []
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        for name, value in attrs:
            if name == "id":
                self.ids.append(value)
            if name in ("href", "src", "action"):
                self.links.append(value)


class WorkView(TestCase):
    def setUp(self):
        item = dict(title="A reply", body="Hello & welcome.\nLonger draft.")
        self.row = dict(operator="community", challenge=False, work=item["body"],
                        artifacts=[item], finding="Good match", question="Where?",
                        source_ids=["S1"], origins=["https://github.com/a/b"])
        self.report = dict(run="abc", cash=30.5, minutes=45, as_of="2026-11-01", goal="Reach players",
                           results=[self.row], sources=[
                               dict(id="S1", claim="Help requested", market="Test", published="unknown",
                                    url="https://example.invalid/"),
                               dict(id="S2", claim="PRIVATE OMITTED")])

    def test_results_and_blockers(self):
        self.report["results"].append(dict(self.row, challenge=True, artifacts=[], work="Supply access"))
        html = render(self.report)
        self.assertEqual(html.count("Hello &amp; welcome.\nLonger draft."), 1)
        for text in ("Reach players", "$30.50", "45 min", "Needs review", "Supply access",
                     "Help requested", "Good match", "https://github.com/a/b", "Drafts only"):
            self.assertIn(text, html)
        self.assertNotIn("PRIVATE OMITTED", html)
        self.assertLess(html.index("Longer draft."), html.index("Help requested"))
        page = Page(html)
        self.assertEqual(page.ids, ["index", "job-1", "job-2"])
        self.assertEqual(set(page.links), {"#" + key for key in page.ids})

    def test_untrusted_data_cannot_create_links_or_scripts(self):
        attack = '\"><script src="x"></script><a href="javascript:x"><img src="x">'
        self.report["run"] = attack
        self.row.update(operator=attack, origins=[attack], artifacts=[dict(title=attack, body=attack)])
        self.report["sources"][0]["url"] = attack
        html = render(self.report)
        page = Page(html)
        self.assertTrue({"script", "img", "form"}.isdisjoint(page.tags))
        self.assertEqual(page.links, ["#job-1", "#index"])
        self.assertIn("default-src 'none'", html)
        self.assertIn("&lt;script", html)

    def test_empty_and_nonduplicated_next_step(self):
        self.row.update(work="Check this first", source_ids=[], origins=[])
        html = render(self.report)
        self.assertIn("Check this first", html)
        self.assertNotIn("Evidence and methods", html)
        self.assertIn("No specialist results", render(dict(self.report, results=[])))
