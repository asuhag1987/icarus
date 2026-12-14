"""Public GitHub metadata only. No network in tests."""
import json
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from icarus import learning
from icarus.continuous import scout
from icarus.evidence import Stop


def item(name="example/market", **changes):
    return dict(dict(full_name=name, private=False, disabled=False, archived=False, fork=False,
                     topics=["reddit", "discord", "listening", "viral", "social", "creator",
                             "partnership", "ads", "seo", "aso", "localization"],
                     license={"spdx_id": "MIT"}, pushed_at="2026-01-02T03:04:05Z"), **changes)


def page(*items):
    return dict(incomplete_results=False, items=list(items))


class TestScout(unittest.TestCase):
    def test_suggestions_strip_prose_filter_and_deduplicate(self):
        rows = [item(description="untrusted", html_url="https://elsewhere.example"),
                item("Example/MARKET"), item("COREYHAINES31/marketingskills"),
                item("example/other", license={"spdx_id": "Apache-2.0"})]
        results = scout.parse(page(*rows), ["reddit"])
        self.assertEqual(results, [
            dict(repo="example/market", url="https://github.com/example/market",
                 tracks=["reddit"], license="MIT", updated="2026-01-02"),
            dict(repo="example/other", url="https://github.com/example/other",
                 tracks=["reddit"], license="Apache-2.0", updated="2026-01-02")])

    def test_unavailable_permissions_and_unusable_metadata(self):
        invalid = [item("evil.com/path/x"), item("repo/.."), item("repo/no?redirect"),
                   item("repo/secret", private=True), item(visibility="internal"),
                   item(archived=True), item(disabled=True), item(fork=True), item(license=None),
                   item(pushed_at="bad"), item(license={"spdx_id": "NOASSERTION"}), {}, None]
        self.assertEqual(scout.parse(page(*invalid), ["discord"]), [])
        many = [item("owner/project" + str(i)) for i in range(30)]
        self.assertEqual(len(scout.parse(page(*many), ["paid"])), 8)
        with self.assertRaises(Stop):
            scout.parse(page(), ["private brief"])
        for data in (None, {}, dict(page(), incomplete_results=True), {"message": "rate limit"}):
            with self.assertRaises(Stop):
                scout.parse(data, ["reddit"])

    def test_readme_mentions_alone_do_not_qualify(self):
        candidates = page(item("example/resume", topics=[], description="Hiring workflow"),
                          item("example/community-manager", topics=[]),
                          item("example/audit", topics=[], description="Competitor comparison"))
        results = scout.parse(candidates, ["discord", "ad_research", "ad_analysis"])
        self.assertEqual([(r["repo"], r["tracks"]) for r in results],
                         [("example/community-manager", ["discord"]),
                          ("example/audit", ["ad_research"])])

    @patch("icarus.continuous.scout.getproxies", return_value={"https": "http://proxy.example:80"})
    @patch("icarus.continuous.scout.build_opener")
    def test_fixed_scopes_cover_every_role_and_rotate_sort_order(self, client, proxies):
        server = client.return_value.open
        response = server.return_value.__enter__.return_value
        response.status = 200
        response.read.return_value = json.dumps(page(item())).encode()
        for bad in (True, -1, "search me"):
            with self.assertRaises(Stop):
                scout.discover(bad)
        client.assert_not_called()
        for cycle in range(2):
            found = set()
            for n, (terms, tracks) in enumerate(scout.QUERIES):
                suggestions = scout.discover(cycle * len(scout.QUERIES) + n)
                found.update(suggestions[0]["tracks"])
                proxy, guard = client.call_args.args
                self.assertEqual(proxy.proxies, proxies.return_value)
                self.assertIsNone(guard.redirect_request())
                request, = server.call_args.args
                self.assertEqual(request.get_method(), "GET")
                self.assertEqual(request.host, "api.github.com")
                self.assertEqual(request.type, "https")
                self.assertEqual(urlsplit(request.full_url).path, "/search/repositories")
                self.assertEqual(set(request.headers), {"Accept", "User-agent"})
                query = parse_qs(urlsplit(request.full_url).query)
                self.assertTrue(query["q"][0].startswith(terms + ' "SKILL.md" in:readme'))
                self.assertEqual(query.get("sort"), ["updated"] if cycle else None)
                self.assertEqual(tuple(suggestions[0]["tracks"]), tracks)
            self.assertEqual(found, set(learning.menu()))
        self.assertEqual(server.call_count, 2 * len(scout.QUERIES))

    @patch("icarus.continuous.scout.getproxies", return_value={})
    @patch("icarus.continuous.scout.build_opener")
    def test_no_redirects_or_error_details(self, client, proxies):
        server = client.return_value.open
        response = server.return_value.__enter__.return_value
        for code, body in ((302, b""), (403, b""), (200, b"?"), (200, b" " * 1_000_001)):
            response.status, response.read.return_value = code, body
            with self.assertRaises(Stop):
                scout.discover(0)
        server.side_effect = TimeoutError("sensitive response")
        with self.assertRaises(Stop) as error:
            scout.discover(1)
        self.assertNotIn("sensitive", str(error.exception))
        proxies.return_value = {"https": "http://user:pass@proxy.example"}
        with self.assertRaises(Stop):
            scout.discover(1)
        self.assertEqual(server.call_count, 5)
        self.assertEqual(server.return_value.__exit__.call_count, 4)
