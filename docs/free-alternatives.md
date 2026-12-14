# Free research for the 16 specialists

Use the free workflow first. It turns approved data into evidence, decisions and assignments for the existing team. It needs Python 3.10+ with SQLite FTS5. No Magister account, hosted model, paid API, deployment or new prompt is required for this step.

```sh
python3 -m icarus.free --demo
python3 -m icarus.free community --demo
python3 -m icarus.free community private/community.json
```

The first command runs all six groups on fictional examples. The second creates only the Reddit, Discord and social example. For the third, adapt the example's `input.json` to a separate private file. Replace `community` with `talent`, `ads`, `search`, `visibility` or `store` as needed. Each group is independent. No strategy or channel is assigned by default.

Inspect the private `report.json`. It includes a fingerprint of the parsed input. A `brief.json` appears only if some work can proceed. Use the printed brief path with [direct work](../README.md#give-one-or-more-workers-a-job) for a separate review or draft. The demo inputs have fixed dates. Time-sensitive venues and ads need current evidence when starting fresh work. Ordinary imports do not retain a copy of the original. Keep it for audit. Limit each input to 2 MB and keep credentials, private messages and identity data out. Use separate briefs for material with different access permissions.

## What changed

Each row links to the exact input, method comparison, source projects and remaining limits. Platform exports are evidence formats. The processing code runs locally. Platform access and permission to use the data remain separate.

| Assignment | Method used | Result on fictional work |
| --- | --- | --- |
| 1. [Community](free-community.md) | Search reduced Reddit listings and Discord messages. Verify local rules and exclusions separately. | A withdrawn source reused as a rule, and mismatched Discord servers, both stopped the draft. |
| 2. [Listening](free-community.md) | Include Google Business Profile reviews. Group matching voices, reposts and original sources before counting. | Four open map requests resolved to three groups. |
| 3. [Content analysis](free-community.md) | Compare repeated organic posts at matching ages on the same surface. | Two follow-up sets split one win each between this approach and choosing the single highest view count. The outcome is inconclusive. |
| 4. [Organic social](free-community.md) | Pass the supported format to the existing writer and [Postiz draft checks](placements.md). | Missing first-use evidence stopped the social handoff. |
| 5. [Creator scouting](free-talent.md) | Search approved yt-dlp fields. Require public status. Compare repeated topic share, views, followers and InfluenceX. | 16 later matches in 30 posts vs 14 for median views and 10 for either other approach. Small sample, one loss in three choices. |
| 6. [Creator deals](free-talent.md) | Compare complete distribution and rights quotes under the rehearsal cap. | The cheapest asset cost USD 25. The eligible placement cost USD 80. No contact route was assumed. |
| 7. [Partnerships](free-talent.md) | Compare eligible offers by the minimum number of possible new users after known overlap. | A smaller club offered at least 250 possible non-users against 20. Unconfirmed access stopped the handoff. |
| 8. [Competitor ads](free-ads.md) | Search selected AdDownloader fields in memory, then check market, media and advertiser duplicates. | English stemming retrieved five of six lesson ads and two false positives. Hold unreviewed candidates. |
| 9. [Ad concepts](free-ads.md) | Turn the observed pattern into two original openings with shared footage, invitation and measure. | A duplicated opening passed free text and failed the structured check. |
| 10. [Paid acquisition](free-ads.md) | Join Singer-format spend to first-party starts. Recalculate at the prior traffic mix. | Identical blended results hid USD 6.67 vs 2.22 per start at the old shares. |
| 11. [SEO](free-search.md) | Check public page snapshots against query and page rows before ranking. | Most impressions picked 15 unclicked impressions. The selected page-query pair had 138. |
| 12. [Search writing](free-search.md) | Count distinct overlapping queries and title support in SearXNG results. Check the destination. | Three links from one site represented one shared query. Another site shared two. |
| 13. [AI search](free-visibility.md) | Score saved answers locally. Separate mentions, target citations, factual review and failures. | 12 of 12 visible-name checks passed vs 9 for the original matcher. |
| 14. [Store writing](free-store.md) | Match the first button against supplied OCR before the iOS screenshot test. | Exact matching got eight decisions right vs five for substring matching. |
| 15. [Store validation](free-store.md) | Combine filename and content checks with the existing store review. | Eight of eight decisions correct vs six for the previous checker. A malformed locale stays isolated. |
| 16. [Localization](free-store.md) | Check local button text, invitation length, substitution counts and order. | A translated draft with reversed positional placeholders was held. Native review remains necessary. |

## Retrieval comparison

We ran [SQLite FTS5](https://sqlite.org/fts5.html) and [scikit-learn 1.8.0](https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.TfidfVectorizer.html) on the same five English queries. Each had five relevant examples and four distractors, shuffled before ranking. At most five results per query were reviewed.

| Method | Relevant found out of 25 | Returned |
| --- | ---: | ---: |
| Literal phrase | 5 | 5 |
| All terms | 10 | 11 |
| TF-IDF words | 15 | 25 |
| TF-IDF character sequences | 21 | 25 |
| All terms with English Porter stemming | 24 | 25 |

Run `python3 -m examples.compare_retrieval` with scikit-learn installed to reproduce [this optional comparison](../examples/compare_retrieval.py). The runtime uses Python’s SQLite module. Use stemming for broader English discovery when review is available. Exact terms are the default for unknown languages. FTS tokenization can lose punctuation and accents. Neither method reliably recovers paraphrases. We do not infer user intent from a text match.

## Getting evidence without a vendor key

Saved, approved exports work offline. For a new public question an optional command can talk to a service the operator already runs on the same machine. The following examples assume separate configured loopback ports.

```sh
python3 -m icarus.free.collect searxng --port 8080 --public-query "booklet page order"
python3 -m icarus.free.collect llama --port 8081 --public-query "Which tile estimators work offline?"
```

[SearXNG](https://docs.searxng.org/dev/search_api.html) needs JSON output enabled. It can forward the approved query to its upstream engines. Use only authorized free sources. [llama.cpp](https://github.com/ggml-org/llama.cpp/tree/master/tools/server) needs a running local chat model. Check model terms and hardware costs. A local answer describes that model only. Both commands make one request to the specified local port, read no brief, follow no redirects and save an unreviewed capture. Inspect it before appending its path with `--capture` to a search or visibility input. Connection tests used a local HTTP replay server and mocks. No live search or model request was made.

## Evidence limits

The old [Magister adapter](magister-input.md) is separate and optional. Nothing here calls it. Icarus can generate a shortlist from permitted material. It has no proprietary keyword volume database, social firehose, private Discord access, automatic ad performance feed or live panel of commercial AI engines. Export preparation, hosting, model inference and human review can cost time or money. Publishing, outreach, ad purchases and account connections are outside this workflow.

[Integration checks](../tests/test_free.py) cover all 16 operators and both community placements with networking disabled. Independent review also exercised fresh fictional decisions covering each role. Deterministic checks ran directly. Tests used recorded or scripted responses or stopped at the private writer request. The exercises did not measure audience response, paid retention, human writing quality or performance against the hosted Magister agent.
