import unittest

from icarus import operators
from icarus.evidence import Stop


ROW = dict(query="pitch exercises", impressions=420, clicks=3, position=6.2)
PAGE = dict(url="https://example.org/pitch", public=True, status=200, noindex=False,
            title="Music practice", queries=[ROW])
DATA = dict(destination="https://example.org/try", cta="Try the first exercise", pages=[PAGE])


class Search(unittest.TestCase):
    def perform(self, data):
        return operators.perform("seo", dict(sources=[], question="What to test?"), data,
                                 lambda **_: self.fail("Unexpected model call"))

    def test_priorities_and_trial(self):
        other = dict(PAGE, url="https://example.org/other",
                     queries=[dict(ROW, impressions=500, clicks=100)])
        result = self.perform(dict(DATA, pages=[other, PAGE]))
        self.assertFalse(result["challenge"])
        self.assertIn("0.71% CTR", result["finding"])
        self.assertIn("417 impressions", result["finding"])
        self.assertIn(PAGE["url"], result["finding"])
        self.assertIn("<title>pitch exercises</title>", result["work"])
        self.assertIn('href="https://example.org/try"', result["work"])
        self.assertIn("first completed trial", result["artifacts"][0]["body"])
        self.assertIn("400 without a click", result["artifacts"][1]["body"])

    def test_search_engine_canonical_can_override_the_declared_one(self):
        duplicate = dict(PAGE,canonical=PAGE["url"],selected_canonical="https://example.org/original")
        self.assertTrue(self.perform(dict(DATA,pages=[duplicate]))["challenge"])
        duplicate["selected_canonical"] = PAGE["url"]
        self.assertFalse(self.perform(dict(DATA,pages=[duplicate]))["challenge"])

    def test_position_and_overlap_inform_the_edit(self):
        for pos in (None,80):
            page = dict(PAGE,queries=[dict(ROW,position=pos)])
            out = self.perform(dict(DATA,pages=[page]))
            self.assertNotIn("<title>",out["work"])
        other = dict(PAGE,url="https://example.org/second")
        self.assertIn("Other pages", self.perform(dict(DATA,pages=[PAGE,other]))["work"])

    def test_withheld_and_blocked_pages(self):
        for flag in (None, False, 1, "yes"):
            private = dict(PAGE, public=flag, url="https://private.example.org/secret")
            out = self.perform(dict(DATA, pages=[private]))
            self.assertTrue(out["challenge"])
            self.assertNotIn("secret", str(out))
            self.assertNotIn(ROW["query"], str(out))
        for change, reason in ((dict(status=None), "status"), (dict(status=301), "301"),
                               (dict(noindex=True), "noindex"), (dict(noindex=None), "robots"),
                               (dict(canonical=PAGE["url"]+"?lang=it"), "canonical")):
            out = self.perform(dict(DATA, pages=[dict(PAGE, **change)]))
            self.assertTrue(out["challenge"])
            self.assertIn(reason, out["finding"])

    def test_tracking_alias_and_self_link(self):
        # Adapted from claude-seo's tracking parameter canonical test.
        alias = "https://EXAMPLE.org:443/pitch?utm_source=book&gclid=abc#one"
        page = dict(PAGE, canonical=alias)
        self.assertFalse(self.perform(dict(DATA, pages=[page]))["challenge"])
        self.assertTrue(self.perform(dict(DATA, destination=alias))["challenge"])
        with self.assertRaises(Stop):
            self.perform(dict(DATA, pages=[PAGE, dict(PAGE, url=alias)]))
        hidden = dict(public=False, url=alias)
        with self.assertRaises(Stop):
            self.perform(dict(DATA, pages=[PAGE, hidden]))
        with self.assertRaises(Stop):
            self.perform(dict(DATA, pages=[dict(PAGE, url="https://example.org/test"), hidden],
                              destination=PAGE["url"]))

    def test_missing_zero_and_empty(self):
        self.assertTrue(self.perform({})["challenge"])
        self.assertTrue(self.perform(dict(pages=[PAGE]))["challenge"])
        page = dict(PAGE, queries=[dict(ROW, clicks=None), dict(query="scales", clicks=0, impressions=0),
                                  dict(query="tuning", clicks=0, impressions=1)])
        out = self.perform(dict(DATA, pages=[page]))
        self.assertIn("0.00% CTR", out["finding"])
        self.assertIn("position unknown", out["finding"])
        self.assertIn("Missing clicks", str(out["artifacts"]))
        self.assertIn("Zero impressions", str(out["artifacts"]))

    def test_invalid_rows_and_urls(self):
        for row in (dict(ROW, clicks=421), dict(ROW, impressions=-5), dict(ROW, clicks=True),
                    dict(ROW, position=0), dict(ROW, position="3"), dict(ROW, query="")):
            with self.assertRaises(Stop):
                self.perform(dict(DATA, pages=[dict(PAGE, queries=[row])]))
        for url in ("http://example.org", "https://127.0.0.1", "https://localhost",
                    "https://[invalid", "https://user@example.org", "https://example.org:99999"):
            with self.assertRaises(Stop):
                self.perform(dict(DATA, destination=url))
        with self.assertRaises(Stop):
            self.perform(dict(DATA, pages=[dict(PAGE, queries=[ROW, ROW])]))

    def test_escaped_copy(self):
        page = dict(PAGE, queries=[dict(ROW, query="</title><b>test")])
        out = self.perform(dict(DATA, pages=[page], cta="Try <exercise>"))
        self.assertIn("&lt;/title&gt;", out["work"])
        self.assertIn("&lt;exercise&gt;", out["work"])
