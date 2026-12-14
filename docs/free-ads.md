# Search saved ads and check first-use costs

```sh
python3 -m icarus.free ads --demo
python3 -m icarus.free ads private/ads.json
python3 -m unittest discover -s tests -p test_free_ads.py
```

The first command uses a fictional hiking planner. The second reads a private export. Inspect the printed report and any brief before starting separate work. Both commands stay offline. The report contains the deterministic comparison and, when supported, a test proposal. Drafting original openings later uses the existing writer.

Use a JSON object with `goal`, `as_of` (YYYY-MM-DD) and either or both inputs below. The demo saves the complete fictional `input.json` next to the report.

## Find ideas in a permitted archive

Supply `query`, `market`, `platform` (one placement) and `archive`. A small example of the archive field follows.

```json
{"data":[{"id":"11","page_id":"81","ad_creative_bodies":["Plan hikes with a local map."]}]}
```

Keep only those string IDs, the body list and optional `ad_creative_link_titles` list. Remove names, personal data, snapshot URLs, paging, access tokens and all other fields beforehand. SQLite searches each title and body separately. All query terms must occur in one version. Use `"english":true` for English stemming. BM25 ranks text matches. The report gives archive IDs for inspection. Textless ads are counted separately. Identical IDs collapse and conflicting versions stop the import.

Review the matching IDs against the permitted originals. Here is one entry in the top-level `review` map.

```json
{"11":{"market":"CA","platform":"Orbit feed","advertiser":"brand-81","family":"cut-11","angle":"start with a map","first_seen":"2026-12-05","last_seen":"2026-12-13","url":"https://archive.example/11"}}
```

Use opaque advertiser labels across aliases and one family across edits. Optionally add a common `asset_id` for reused media. Supply observed dates and stable public HTTPS links. The only supported source query is `?id=` with that ad ID. Use `{"off_topic":true}` for an unrelated match. Unreviewed matches hold the comparison. Other markets, placements and sightings older than 30 days are excluded. Narrow the query if over 60 eligible ads remain.

Add a clean HTTPS `destination` and an observable `first_use` for a handoff. [Ad research](ad_research.md) checks for a repeated angle across distinct advertisers and families. A unique leader can feed `ad_analysis`, which checks two distinct openings with shared footage, invitation and measurement. Raw ad copy stays out of the brief. The supplied labels, dates, coverage and rights need independent verification. A repeated angle establishes neither permission to reuse media nor competitor results.

## Check the team's own spending independently

Supply `first_use` and `owned`. Keep one ad-level row per day from a single account with a common reporting time zone. This excerpt shows one day of the required 14 consecutive days immediately before `as_of`.

```json
{"currency":"USD","complete":true,"comparable":true,
 "ads_insights":[{"ad_id":"A","date_start":"2026-12-13","date_stop":"2026-12-13","spend":8}],
 "starts":{"A":{"2026-12-13":3}}}
```

Project the daily reporting dates to YYYY-MM-DD. Use whole-cent USD amounts and up to 100 stable ad IDs. Join separately measured unique first uses by attributed ad and date. Deduplicate users upstream, confirm event definitions, maturity and complete comparable attribution before setting both flags. Use zero only for a measured zero. Missing, extra or duplicate days and zero weekly exposure for an ad fail validation.

[Paid](paid.md#traffic-mix) compares the blended cost per start with the later cost at the earlier spend shares. It runs even if creative research is held. It cannot attribute cause, change budgets or authorize spending.

## What was tested

[Local tests](../tests/test_free_ads.py) use fictional inputs. A fresh search for “glaze pots” used ten texts including six pottery lessons.

| Method | Lessons found | Other matches | Approximate time per search |
| --- | ---: | ---: | ---: |
| Case-insensitive substring | 1/6 | 1 | 0.001 ms |
| SQLite FTS5 Unicode61 | 3/6 | 1 | 0.59 ms |
| SQLite FTS5 English Porter | 5/6 | 2 | 0.59 ms |

Median of five batches of 100 in-process searches, including index creation, Python 3.12.16 and SQLite 3.53.1 on one machine. All missed a paraphrase. English stemming added a retail false positive. The scripted writing check caught identical openings that passed the ordinary text check. It cannot judge originality or production quality. Two separate simulations both went from USD 2.86 to 2.22 per start. Holding shares fixed gave USD 6.67 in one and USD 2.22 in the other. No credits, account connections, model calls, customer acquisition or live comparison with Magister were involved.

## Source decisions

- Ran Python's bundled [SQLite FTS5](https://www.sqlite.org/fts5.html) with [BM25](https://github.com/sqlite/sqlite/blob/ccd445d76a9362c63add000354fac84ba9022176/ext/fts5/fts5_aux.c#L693). Reviewed its [ranking tests](https://github.com/sqlite/sqlite/blob/ccd445d76a9362c63add000354fac84ba9022176/ext/fts5/test/fts5rank.test). SQLite is [public domain](https://www.sqlite.org/copyright.html).
- Reviewed [AdDownloader 0.3.0](https://github.com/Paularossi/AdDownloader/blob/a682599b2507262416a438e3933d1cae24252a73/AdDownloader/adlib_api.py#L285) and its [GPL-3.0-or-later metadata](https://github.com/Paularossi/AdDownloader/blob/a682599b2507262416a438e3933d1cae24252a73/pyproject.toml). Its live collector needs an authorized Meta developer token and targets Python below 3.12.
- Reviewed Singer [tap-facebook daily retrieval](https://github.com/singer-io/tap-facebook/blob/62dbec4633e5a708110177c4dbacb81716bc76f0/tap_facebook/__init__.py#L749), its [ads_insights schema](https://github.com/singer-io/tap-facebook/blob/62dbec4633e5a708110177c4dbacb81716bc76f0/tap_facebook/schemas/ads_insights.json) and [AGPL-3.0 license](https://github.com/singer-io/tap-facebook/blob/62dbec4633e5a708110177c4dbacb81716bc76f0/LICENSE). It needs authorized account access. Neither collector ran or contributed code. Only selected field shapes were exercised. Extraction completeness and live compatibility remain unverified.
