"""Synthetic cases for the offline creator desk."""
import unittest
from html import escape

from icarus.execution_view import render


class ExecutionView(unittest.TestCase):
    def setUp(self):
        self.spec = dict(sender="Sender A", goal="Goal A", assignment="Assignment A",
                         destination="https://example.org/start?a=1&b=2", slots=1, ceiling_cents=101203)
        self.row = dict(id="C1", name="Creator one", state="Draft", next_step="Check details",
                        contact="Address A", rates="Unknown", caution="Check timing", example="Item A",
                        profile="https://example.org/profile", example_url="https://example.org/item",
                        contact_url="https://example.org/contact",
                        draft=dict(subject="Question", body="First line\n\nSecond line",
                                   invitation="Try this", production="Instructions A"))

    def test_rank_and_preview(self):
        page = render(self.spec, [self.row, dict(self.row, id="C2", name="Creator two")])
        self.assertEqual(page.count("<!--PREVIEW-->"), 1)
        self.assertLess(page.index("</header>"), page.index("<!--PREVIEW-->"))
        self.assertLess(page.index("<!--PREVIEW-->"), page.index("Creator one"))
        self.assertLess(page.index("Creator one"), page.index("Creator two"))
        self.assertEqual(page.count('<details class="creator" open>'), 1)
        for value in [*self.row["draft"].values(), *self.spec.values(), *self.row.values()]:
            if isinstance(value, str):
                self.assertIn(escape(value), page)
        for value in ("$1,012.03", "sends no messages", "Copy message", "Production brief",
                      "navigator.clipboard", "execCommand", "default-src 'none'", "script-src 'sha256-"):
            self.assertIn(value, page)
        for value in ("<form", "mailto:", "<script src", "fetch(", "<iframe"):
            self.assertNotIn(value, page)

    def test_untrusted_text_and_links(self):
        attack = '"><script>bad()</script><!--PREVIEW-->'
        row = dict(self.row, id=attack, name=attack, evidence=attack, draft=dict(self.row["draft"], body=attack),
                   contact_url="javascript:alert(1)", profile="https://[", example_url="http://example.org")
        for link in ("data:text/html,test", "//example.org", "https://a:b@example.org",
                     "https://example.org:bad", "https://example.org?token=secret"):
            page = render(dict(self.spec, goal=attack, destination=link), [row])
            self.assertNotIn("href=", page)
            self.assertNotIn(attack, page)
            self.assertEqual(page.count(escape(attack)), 5)
            self.assertEqual(page.count("<!--PREVIEW-->"), 1)

    def test_empty(self):
        page = render(dict(self.spec, ceiling_cents=0), [])
        self.assertIn("No inquiries to review.", page)
        self.assertIn("$0.00", page)

    def test_withhold_copy_for_inactive_drafts(self):
        for state in ("Pass","Reserve","Review quote","Awaiting reply"):
            page=render(self.spec,[dict(self.row,state=state)])
            self.assertNotIn('Copy message',page)
            self.assertNotIn(self.row["draft"]["body"],page)
