# Specialist trials • 14 December 2026

For current sourcing and data checks, see the [free alternatives trial](free-alternatives.md). The founder sets strategy. We evaluated [Magister](magister-input.md) first, then worked through the roster beginning with Reddit and Discord. The outcome is an engineering rehearsal and a shortlist of methods for further use. No campaign was run. No specialist has yet been compared with a senior human doing the same work.

## Finding a useful method

Three separate AI writing sessions per product worked through the same eight briefs in order. Each got the same fictional product, job question, assigned evidence and resource limits. A separate session shuffled labels per task. A fresh AI reviewer for each product assessed anonymous work for usefulness, factual accuracy and feasibility. The target was about 65 words per job. The three alternatives were a generalist, the existing Icarus guidance and a generalist using one relevant reference from [Corey Haines](../references/marketing/index.json).

These were independent chat work samples, separate from the automated Python tests. Sessions shared a model family. Each session saw the product's set of tasks. One judge reviewed each product. No one tested the hosted Magister agent or the full multi-document writer in this comparison. Example files contain briefs, not an identical replay of the judgments.

| Writing job | [Ink timer](../examples/desk-trial.json) | [Plant reminder](../examples/desk-confirmation.json) | Practical lesson |
| --- | --- | --- | --- |
| Listening | Single guide | Single guide | A dry-time question and a smudge complaint may be related. They do not establish the same need. |
| Creator scouting | Single guide | Icarus | Distribution, organic evidence and the actual fee can change who qualifies. |
| Partnerships | Single guide | Single guide | 220 potentially new members is a ceiling. Turnout remains unknown. |
| Ad concepts | Single guide | Icarus | Each opening must be filmable with the supplied assets. |
| Search writing | Generalist | Icarus | Answer the actual question, preserve exact link text and test a first use. |
| AI search | Generalist | Icarus and single guide tied | A missing answer, a factual error and an unrelated citation are different failures. |
| Store writing | Icarus | Icarus | Change a single screenshot line and verify the feature on the build. |
| Localization | Icarus | Icarus | Surface the language switch and verify the final action. |

The same method won both products on four jobs. The other results changed or tied. Earlier [default comparisons](method-selection.md) used different cases and methods. These small trials do not justify a global switch. The [production example](../examples/desk-production.json) uses the four repeat choices explicitly. `writer: focused` selects one pinned guide for any of these eight jobs. Its store reference is iOS only. Original defaults remain available and unchanged.

## All 16 assignments

The work samples used fictional products, caller-supplied inputs and local tests with simulated writer replies. Optional fields activate the corresponding checks. The links show what informed each decision or how it is tested.

| Role | What changed | Evidence and next test |
| --- | --- | --- |
| 1. Community | [Reddit and Discord](rooms.md) can prepare an exercise when a disclosed maker contribution is allowed but links are forbidden. Removed, filtered or pending attempts stop a repeat. A Reddit rule URL from another subreddit is held. | [Placement tests](../tests/test_rooms.py). Confirm member eligibility and check visibility after any future authorized post. |
| 2. Listening | Group repeated voices and syndicated material using the existing identity method. Opaque group keys stay out of writer requests. | [OpenListen](https://github.com/Paul-Taiwo/openlisten/blob/9e2dee05d3fcc7964987755f7376a15441aed758/packages/sources/src/reddit/createRedditAdapter.ts) is a possible input. [Test](../tests/test_observations.py) de-duplication before counting distinct needs. |
| 3. Content analysis | Separate paid, organic and unknown delivery. Compare starts and engaged views separately. Paid groups cannot establish an organic repeat. | [YouTube definitions](https://developers.google.com/youtube/analytics/metrics). Check a later batch of posts, including misses. |
| 4. Organic social | Preflight a [Postiz draft](placements.md) against its actual channel limit and link placement, then package it locally. | [Feed export test](../tests/test_operator_social.py) and [video link rules](https://support.google.com/youtube/answer/13748639). Still needs an owned account and finished media to publish. |
| 5. Creator scouting | Reuse [creator economics](creators.md) on the shortlist. Compare median views to followers, flag one-offs and omit exposure prices for production-only quotes. | Verify organic audience and later views. A high ratio is only a discovery signal. |
| 6. Creator deals | Request specific quote coverage for reposting, paid reuse or ads under a creator's identity. Reject mismatched quotes before selection. | [YouTube partnership access](https://support.google.com/youtube/answer/15672082) and [TikTok Spark Ads](https://ads.tiktok.com/resources/help/article/spark-ads). A scope in a quote grants no rights. |
| 7. Partnerships | Calculate a range for potentially new members when some overlap is unknown. Never assume all unmatched members are new. | [Crossbeam account mapping](https://help.crossbeam.com/en/articles/5303061-account-mapping-matrix) informed this comparison. Follow distinct first uses after a placement. |
| 8. Competitor ads | Merge renamed advertisers and identical media by stable IDs before counting independent examples. | [Alias and family tests](../tests/test_operator_ad_research.py). Use [local ad search](free-ads.md) for examples. A listing cannot establish conversion. |
| 9. Ad concepts | Require two distinct openings with a shared body, invitation and measure in the structured version. | [Google Ads experiments](https://support.google.com/google-ads/answer/7281575). Review both actual cuts for other differences. |
| 10. Paid acquisition | Optional cost-per-start ceiling across both complete weeks in addition to the [mix check](paid.md#traffic-mix). | [Case](../tests/test_operator_paid.py) improves from USD 8 to 4 and still misses a USD 7.99 two-week requirement. No budget action. |
| 11. Search analysis | Compare the indexed canonical with the declared page. Withhold the wrong edit. | [Google guidance](https://developers.google.com/search/docs/crawling-indexing/canonicalization-troubleshooting). Requires current URL Inspection evidence. |
| 12. Search writing | Freeze the anchor and destination, check title length, include a measurement field. | [Anchor example](https://marketingbenchmark.ai/runs/20261123-054845-e60ea809/tasks/blog-post) and [Google](https://developers.google.com/search/docs/crawling-indexing/links-crawlable). Verify the published link if later authorized. |
| 13. AI search | Separate the reviewed claim status from citation support. Check [saved answers](free-visibility.md) and count missing responses separately. | [Promptfoo's retrieval tests](https://github.com/promptfoo/promptfoo/blob/main/site/docs/guides/evaluate-rag.md). Check factual accuracy on the actual answers, then re-run the same questions. |
| 14. Store writing | Hold name and subtitle constant while changing only the proposed screenshot copy. Check field lengths. | [Apple treatments](https://developer.apple.com/help/app-store-connect/create-product-page-optimization-tests/configure-test-treatments/). Needs images and a build to verify the promise. |
| 15. Store validation | Check supplied account locales before [export](store_check.md). Keep valid packages when another locale fails. | [Fastlane](https://docs.fastlane.tools/actions/deliver/). Verify actual supported languages with the relevant console. |
| 16. Localization | Preserve named and numbered substitutions and the sequence of common positional substitutions. Bound public copy separately from the review note. | [Weblate](https://docs.weblate.org/en/latest/admin/checks.html) informed [these checks](../tests/test_pieces.py). Complex ICU formats, copy fit and native fluency still need review. |

## Use the changes

Run `python3 crew.py work examples/desk-production.json` for the eight writing jobs. The host receives draft requests. Returning the replies completes the work. The input uses the following optional fields in each job's `data`. The two comparison files above are plain briefs and can be run separately.

- `measurements` holds a map keyed by visible evidence IDs. For listening, give opaque voice and origin IDs plus a reviewed theme. Creator samples need comparable views. Partnership counts need members, matched and existing users within the match. The AI search example codes individual answers. Never infer those codes from a brand visibility score.
- `production` selects the structured output for ad concepts, search copy, iOS copy or localization. Use the [example JSON](../examples/desk-production.json) for the fields. Product claims, safety and commercial judgment still need review. Check the rendered output in addition to the structured fields.
- For content patterns, optional post fields `metric` and `paid` distinguish `views` from `engaged_views` and paid from organic. Omit an unknown paid flag. Set `export` to `postiz` on a social job with an explicit platform and destination.
- For creator deals, set `required_uses` and each candidate's `quoted_uses` to arrays drawn from `repost`, `paid_reuse` and `creator_handle_ads`. Confirm channel, term and actual rights before reuse.
- Ad rows can supply `advertiser_id` and `asset_id`. Use reviewed stable identifiers. On paid campaigns, `expansion.max_cost_per_start_usd` is a positive first-use threshold in dollars, separate from subscriber cost.
- On search pages, `selected_canonical` records the search engine's URL. Store validation accepts a `supported_locales` map such as `{"ios":["en-US"],"play":["es-MX"]}`. Include it when the exact store configuration is known.

The next hiring decision requires fresh human work samples, blinded professional review and authorized experiments with attributable first uses, paid users and retention. The [hiring standard](standard.md) describes the evidence needed.
