# Search without Magister credits

Run the fictional booklet case, then inspect its private input, report and draft brief. For a reviewed export, the second command appends one saved SearXNG response. Repeat or omit `--capture` as needed.

```sh
python3 -m icarus.free search --demo
python3 -m icarus.free search private/search.json --capture private/result.json
```

Both imports run offline. Supply `goal`, the bare target `domain` and either or both sources below. Use one market and comparable settings per run. Remove personal data, credentials and private text first.

* **Measured queries.** Use public [page snapshots](seo.md) and their query rows, or join `gsc` to snapshots by exact page URL. Accepts [Report.to_dict()](https://github.com/joshcarty/google-searchconsole/blob/9ab5a2651c3eb06d862d4b604babd84cbb7b48c0/src/searchconsole/query.py) rows or an object with `dimensions` and `rows`. Give the actual page and query dimension order for API `keys`. Supply one finalized window with at most 20 pages and 50 unique queries per page. The [Google breakdown](https://developers.google.com/webmaster-tools/v1/how-tos/all-your-data) can lose data. We rank eligible pairs by impressions minus clicks and show one priority page per query. Counts stay with that page.
* **Saved search results.** Use `serps` or attachments, up to 50 distinct [JSON responses](https://docs.searxng.org/dev/search_api.html). Each needs `query` and `results` with public URLs. Optional fields include result titles, suggestions and unresponsive engines. Each external host earns one overlap per query containing both it and the target among the first ten results. Target subdomains count as owned. External hosts remain separate except for leading `www.`. Repeated listings, missing engines and partial coverage can distort comparisons.

[SQLite FTS5](https://sqlite.org/fts5.html) checks the first 100 distinct new suggestions against the first 500 characters of external titles. We rank by distinct hosts with consecutive matching tokens, retaining five example hosts. If the target never appeared, `research_hosts` ranks sources to inspect by how many query phrases appear in their corresponding titles, then query coverage. These sources alone yield no writing job. No global volume, ranking, commercial competition or acquisition follows from these observations.

The report shows ten entries at most per shortlist. Optional `facts` are public URL and claim objects. The brief sends measured observations to `seo`, then the proposed edit to `search_copy`. Provide a distinct approved HTTPS `destination` and `cta`, or the SEO blocker stops copy. Suggestions or overlap alone can go straight to the writer. Set `title_limit` with both route fields to check the exact anchor and title length. The source links identify formats, and hashes cover eligible page snapshots and saved responses. The writer receives up to three query examples per shared host. Raw result titles and snippets stay out of the brief.

## Offline checks

[Six tests](../tests/test_free_search.py) include a simulated writer handoff. These comparisons use identical fictional evidence.

| Check | Simple selection | Selected using the report |
| --- | --- | --- |
| Booklet query | Most impressions, 15 unclicked | 138 unclicked |
| Suggested phrase | First suggestion, zero matching hosts | Two matching hosts |
| Search overlap | Most links, one shared query | Two shared queries |
| Loom research with no target results | Four listings, zero title matches | Guide with matches on both queries |

On this machine the median of five warm batches of 100 booklet imports was 0.345 seconds. Data preparation, hosting and writing are separate. The checks test counting and routing only.

We ran the unchanged [SearXNG serializer](https://github.com/searxng/searxng/blob/24d2ed53d4df3d2693700beae5c2db3a610e67e3/searx/webutils.py) (AGPL-3.0, [tests](https://github.com/searxng/searxng/blob/24d2ed53d4df3d2693700beae5c2db3a610e67e3/tests/unit/test_webapp.py)) and google-searchconsole Report class (MIT, [tests](https://github.com/joshcarty/google-searchconsole/blob/9ab5a2651c3eb06d862d4b604babd84cbb7b48c0/tests.py)) in isolation with fictional objects. Three captures and both dimension orders reproduced the demo report. Neither service was run live. [SQLite](https://sqlite.org/copyright.html) is public domain. [SerpBear](https://github.com/towfiqi/serpbear/blob/414ec8e441b1ae794ea7738c9e4c533a7c5e5dbc/pages/research/index.tsx) (MIT) gates keyword ideas on Google Ads. [OpenSEO](https://github.com/every-app/open-seo) (MIT) offers metered DataForSEO research. We did not run those integrations.
