"""Fictional results, no live searches or model calls."""
import unittest

from icarus import work
from icarus.evidence import Stop, encode
from icarus.free import search


class Search(unittest.TestCase):
    def test_booklet_baselines_and_handoff(self):
        data = search.demo()
        out = search.run(data)
        r = out["report"]
        self.assertEqual(r["baseline"], dict(most_impressions="fold home", most_result_rows="shop.example",
                                              first_new_suggestion="booklet price"))
        self.assertEqual([k["unclicked"] for k in r["keywords"]], [138, 15])
        self.assertEqual([(c["domain"], c["overlap"]) for c in r["competitors"]],
                         [("bind.example", 2), ("print.example", 1), ("shop.example", 1)])
        self.assertEqual(r["ideas"][0]["title_hosts"], ["bind.example", "print.example"])
        self.assertEqual(r["ideas"][1]["title_count"], 0)
        self.assertNotIn("impressions", encode(r["ideas"]))
        self.assertEqual(search.run(data), out)

        def reply(stage, payload, **_):
            self.assertEqual(stage, "search_copy_specialist")
            self.assertIn("138 without a click", payload["assignment"]["deliverable"])
            self.assertIn("bind.example", payload["sources"][1]["claim"])
            return dict(finding="Check intent first.", challenge=False, source_ids=["S1", "S2", "S3"],
                        work="Private draft.", pieces=dict(title="Booklet page order", anchor_text=data["cta"],
                        answer="Enter the number of pages to preview each side of a sheet.",
                        measurement="Measure completed previews per organic entrance."))
        seo, copy = work.run_jobs(work.prepare(out["brief"]), "2026-12-14", reply)
        self.assertFalse(seo["challenge"] or copy["challenge"])
        self.assertIn("[Preview page order](https://fold.example/preview)", copy["work"])

    def test_only_page_level_counts_and_missing_path(self):
        data = search.demo()
        data["pages"].append(dict(data["pages"][0], url="https://fold.example/other"))
        data["gsc"].append(dict(data["gsc"][1], page=data["pages"][1]["url"], impressions=42))
        for key in ("cta", "title_limit", "serps"):
            del data[key]
        out = search.run(data)
        first = out["report"]["keywords"][0]
        self.assertEqual((first["pages"], first["impressions"]), (2, 140))
        jobs = work.run_jobs(work.prepare(out["brief"]), "2026-12-14", lambda **_: self.fail("Blocked copy"))
        self.assertTrue(all(j["challenge"] for j in jobs))
        self.assertIn("Other pages", jobs[0]["work"])

    def test_raw_search_console_dimensions_and_suppression(self):
        url = "https://native.example/seed"
        page = dict(public=True, status=200, noindex=False, url=url)
        hidden = dict(public=False, url=url+"/private")
        for dims, keys in [(["query", "page"], ["seed mix", url]), (["page", "query"], [url, "seed mix"])]:
            rows = [dict(keys=keys, impressions=4.0, clicks=0.0, position=2.5, ctr=1.0),
                    dict(keys=[hidden["url"] if k=="page" else "withheld" for k in dims])]
            data = dict(domain="native.example", goal="Choose a seed mix.", pages=[page, hidden],
                        gsc=dict(dimensions=dims, rows=rows))
            out = search.run(data)
            self.assertEqual(out["report"]["keywords"][0]["unclicked"], 4)
            self.assertEqual(out["report"]["coverage"]["unmatched_rows"], 1)
            self.assertNotIn("/private", encode(out))
            self.assertNotIn('"withheld"', encode(out))
            self.assertIsNone(search.run(dict(data, pages=[dict(page, noindex=True)]))["brief"])
            with self.assertRaises(Stop):
                search.run(dict(data, facts=[dict(url=hidden["url"], claim="Not public.")]))
            rows[0]["clicks"] = 0.5
            with self.assertRaises(Stop):
                search.run(data)

    def test_fresh_cold_start_no_target_or_suggestions(self):
        # The same listing host floods one query. A guide covers both topics.
        host = "https://guide.example/"
        seed = "loom width"
        serps = [
            dict(query=seed, results=[dict(url=f"https://list.example/{i}", title="Loom listings") for i in range(4)]
                 + [dict(url=host+"a", title="How to choose loom width")]),
            dict(query="warp length", results=[dict(url=host+"b", title="Warp length calculator")])]
        data = dict(domain="weave.example", goal="Plan a warp.", serps=serps)
        out = search.run(data)
        r = out["report"]
        self.assertIsNone(out["brief"])
        self.assertFalse(r["competitors"] or r["ideas"] or r["keywords"])
        self.assertEqual(r["baseline"]["most_result_rows"], "list.example")
        self.assertEqual(r["research_hosts"][0], dict(host="guide.example", queries=[seed, "warp length"],
                                                      title_queries=[seed, "warp length"]))
        self.assertEqual(r["research_hosts"][1]["title_queries"], [])
        serps[1]["results"].append(dict(url="https://docs.weave.example/b"))
        out = search.run(data)
        self.assertEqual(out["report"]["competitors"], [
            dict(domain="guide.example", overlap=1, queries=["warp length"])])
        self.assertEqual(work.prepare(out["brief"])["jobs"][0]["operator"], "search_copy")

    def test_rejected_pages_cannot_create_overlap_or_title_evidence(self):
        hidden = "https://reef.example/trash"
        external = "https://outside.example/private"
        data = dict(goal="Learn reef names.", domain="reef.example",
                    pages=[dict(url=hidden, public=False), dict(url=external, public=False)],
                    serps=[dict(query="reef lesson", results=[
                        dict(url=hidden), dict(url="http://www.reef.example/%74rash/?utm_medium=test#part"),
                        dict(url=external+"/", title="Reef lesson"), dict(url="https://else.example")])])
        out = search.run(data)
        self.assertIsNone(out["brief"])
        self.assertEqual(out["report"]["coverage"]["skipped_urls"], 3)
        self.assertEqual(out["report"]["coverage"]["with_target"], 0)
        self.assertNotIn("outside.example", encode(out))
        with self.assertRaises(Stop):
            search.run(dict(data, exclude=["else.example"]))

    def test_saved_response_boundaries(self):
        hits = [dict(url="https://fakefold.example/a", title="Booklet page pairs", content="omitted"),
                dict(url="http://www.fakefold.example/b", title="Booklet page pairs"),
                dict(url="https://127.0.0.1/private")] + [dict(url="https://print.example/")] * 7
        capture = dict(query="Booklet page order", suggestions=["Booklet page pairs", "booklet PAGE PAIRS"],
                       results=hits+[dict(url="https://fold.example")], unresponsive_engines=[["test", "timeout"]])
        data = dict(goal="Try folding.", domain="fold.example", serps=[capture])
        out = search.run(data)
        r = out["report"]
        self.assertEqual(r["competitors"], [])
        self.assertEqual([i["title_count"] for i in r["ideas"]], [1])
        self.assertEqual([r["coverage"][k] for k in ("skipped_urls", "truncated", "partial")], [1, 1, 1])
        self.assertNotIn("127.0.0.1", encode(out))
        self.assertNotIn('"omitted"', encode(out))
        capture["suggestions"] = [f"term {i}" for i in range(125)]
        self.assertEqual(search.run(data)["report"]["coverage"]["omitted_suggestions"], 25)
        for other in (dict(capture, query=" bookLET   page order "), dict(error="no engine"),
                      dict(query="x@example.org", results=[]), dict(query="other", results={})):
            with self.assertRaises(Stop):
                search.run(dict(data, serps=[capture, other]))
