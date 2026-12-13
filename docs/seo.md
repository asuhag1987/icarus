# Organic search

The `seo` operator uses a private snapshot to suggest one page edit and a route to first use. It makes no network or model calls. It cannot inspect a live page, publish a change or verify demand.

Use this fictional job data to try it.

```json
{
  "destination": "https://example.org/try",
  "cta": "Try the first exercise",
  "pages": [
    {
      "url": "https://example.org/pitch",
      "public": true,
      "status": 200,
      "noindex": false,
      "canonical": "https://example.org/pitch",
      "title": "Music practice",
      "queries": [
        {"query": "pitch exercises", "impressions": 420, "clicks": 3, "position": 6.2}
      ]
    }
  ]
}
```

Use approved, public HTTPS pages and sanitized query text. Omit private material entirely because the job itself is saved. Supply up to 20 pages and 50 unique queries per page from one finalized web search reporting period, property and filter set. Combine rows by page and query before submitting. Use whole counts. Leave unmeasured values null. Position is an optional average. Title and absolute canonical URL are optional. Supply an approved invitation and a distinct HTTPS trial destination to complete the draft.

Explicit public opt-in, HTTP 200 and a checked absence of noindex are required. Check both HTML and response headers, including any applicable bot-specific rules. A different declared canonical triggers review. Missing canonical data leaves the preferred URL unverified. These checks cannot confirm indexing. Respect intentional restrictions.

## Reading the result

When average position is missing or beyond ten, review search intent and rank before trying a title change. Ten is a local triage heuristic. Even at higher positions, compare similar devices, markets and positions. If multiple eligible pages share a query, check whether they answer different needs. See [Google's analysis](https://developers.google.com/search/blog/2022/04/performance-optimization-bubble-chart) and [Corey Haines's ranking workflow](https://github.com/coreyhaines31/marketingskills/blob/64d38bd2457a813a7c8db1f2f7d0a0cd87bdecb1/skills/seo-audit/references/rankings-push.md).

The shortlist orders up to three page and query pairs by impressions minus clicks, breaking ties by impressions then URL and query. This measures exposure without a click. It cannot predict incremental clicks or trials. A high-volume, low-ranking result can lead the list. Check relevance, position and the actual results page before deciding whether a title change makes sense. A missing count or zero impressions excludes a row. Measured zero clicks with positive impressions remains eligible.

For this example, three clicks in 420 impressions gives 0.71% CTR. Test the proposed title only if the page delivers the promised exercise. For a separate invitation test, follow the link from mobile to a completed exercise. Use consented first-party reporting to compare unique new exercisers from organic landings on the page across equal periods. Search queries are aggregate evidence. Do not assign them to individual visitors.

## Reuse and limits

* [Claude SEO page checks](https://github.com/AgriciDaniel/claude-seo/blob/7f969d9f7ad56af2bd3883b0f18280a009e2c60f/scripts/page_checks.py) and [tests](https://github.com/AgriciDaniel/claude-seo/blob/7f969d9f7ad56af2bd3883b0f18280a009e2c60f/tests/test_page_checks.py) informed the eligibility checks. The worker adapts URL matching and the tracking parameter test under [MIT](../licenses/seo-MIT.txt). It preserves trailing slashes, escape spellings and ref parameters to avoid merging potentially distinct pages. The full scanner needs HTML and extra packages.
* [Google Search Console for Python](https://github.com/joshcarty/google-searchconsole/blob/9ab5a2651c3eb06d862d4b604babd84cbb7b48c0/src/searchconsole/query.py) provides a report model with dimension keys and optional position. We use the fields offline and calculate CTR from counts. No API authentication or client installation is needed. [Google's reporting guide](https://developers.google.com/webmaster-tools/v1/how-tos/all-your-data) explains why page and query breakdowns can omit data.
* [Lighthouse](https://github.com/GoogleChrome/lighthouse/blob/92b9d1fa61c4fd19869925292df48a488273f8f1/core/audits/seo/is-crawlable.js) considers browser, header, crawler and robots evidence unavailable here. A reviewer supplies the noindex determination. The ranking and trial handoff are local decisions.
