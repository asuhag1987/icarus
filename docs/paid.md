# Paid acquisition

The `paid` worker prepares an ad and a proposed campaign for review. It has no platform permissions. A hold still returns creative. It can start with just the brief and an empty data object. Supply a verified destination to complete the invitation. A platform is optional.

```json
{
  "platform": "Example feed",
  "destination": "https://example.org/try"
}
```

For a campaign already running, add its current `daily_cap_usd` and an array named `daily`. Each entry looks like `{"date":"2026-03-17","spend_usd":8,"starts":2}`. Supply one campaign, one consistent definition of a first use, and one reporting timezone matching the brief. Use unique dates within the 14 days immediately before the observation date. Use zero for measured zero and null for missing starts. Spending and caps are nonnegative USD amounts in whole cents.

To consider raising an existing cap, provide the rule agreed before inspecting results. For example, a campaign might use the following fictional plan.

```json
{"expansion":{"min_weekly_starts":12,"mature":true,"comparable":true,"max_daily_usd":25}}
```

Both weeks must meet the minimum. Confirm that conversions have matured and that campaign, source, event, attribution, time zone and currency are comparable. Missing evidence keeps the old daily cap. The maximum bounds the proposed increase. Each release still needs authorization. The example numbers are specific to this illustration. This approach draws on [OpenMarketing's tracking workflow](https://github.com/babakhalid/openmarketing/blob/57ba6d395530823acbcd5d535be432d48b598a4e/skills/ad-tracking/SKILL.md) and [Marketing Skills' operating check](https://github.com/coreyhaines31/marketingskills/blob/64d38bd2457a813a7c8db1f2f7d0a0cd87bdecb1/skills/ads/references/operating-check.md).

The operator compares the last two complete seven-day windows. Incomplete coverage, unavailable cost per start, higher costs or delivery below budget block an increase above the current cap. Historical data without a cap produces a hold. Missing or zero available funds also produce a hold. The daily maximum times duration cannot exceed the available allocation. These are limits on a proposal. The operator never assumes account eligibility, publishes or spends money.

The worker adapts [LangChain's comparisons](https://github.com/langchain-ai/paid-media-agent/blob/7cc391c452657e438d3d5f37f52845eefec120c0/src/paid_media_agent/tools/compute.py), [pacing](https://github.com/langchain-ai/paid-media-agent/blob/7cc391c452657e438d3d5f37f52845eefec120c0/src/paid_media_agent/tools/summary.py) and [budget review](https://github.com/langchain-ai/paid-media-agent/blob/7cc391c452657e438d3d5f37f52845eefec120c0/workspace/skills/paid-media-wiki/bidding-and-budget.md). It uses stricter calendar coverage and the specific campaign's first uses. Before approving, confirm audience access, destination, commercial rights, actual platform settings and whether there is enough evidence to act.

The ad draft contains customer copy and the supplied link only. Production directions and first-use attribution checks are separate. Setup includes asset creation, configuration and verification within the available minutes. Missing destination or time also requires a hold.

A positive proposal separates the first amount at risk from a conditional balance. Pause at the first spending cap or the checkpoint day, whichever comes first. A one-day test uses half its ceiling rounded down to cents. The minimum number of verified starts is a proposed decision rule, never a forecast. Stop below the threshold. Hold on uncertain attribution or an unenforceable cap. Meeting the target allows a fresh approval request only. The worker prepares these instructions and cannot monitor or pause an account.

## Traffic mix

Run `python3 crew.py work examples/paid-mix.json`. This uses no model, credentials or network. The [example](../examples/paid-mix.json) includes period totals from [GoMarble case 011](https://github.com/gomarble-ai/performance-marketing-eval/tree/9e4ea8e5de4df10842e8b1e173dc4e69d2f10869). Its public answer key was available during development. This reproduces a calculation from a simulated account. No agent took the complete benchmark or fetched a live account.

| Measure | Result |
| --- | --- |
| June 19 through July 5, 2026 | 166 clicks on 21,222 impressions, or 0.7822% |
| July 6 through July 22, 2026 | 283 clicks on 29,847 impressions, or 0.9482% |
| Relative change | Up 21.2% |
| Later rates weighted by earlier impression shares | 0.6702%, down 14.3% relative to the first period |
| Campaigns with declining rates | Four of five, representing 94.3% of later impressions |

The campaign with the largest change in share went from 88.0% of impressions to 71.0%. Its click rate was below the account average. The shift toward other campaigns lifted the headline rate enough to mask a decline at the original mix. This cannot tell us how many people tried the product.

To reproduce the inputs, use the record for `GM-FRONTIER-GADS-MIXSHIFT-011` from the pinned project's `data/fixtures.jsonl`. Group all 128 rows of `payload.output.results` by campaign ID and the two periods above. Use the corresponding unique campaign names as display keys. Sum clicks and impressions independently before dividing. The [test](../tests/test_paid_mix.py) uses the resulting totals. The [calculation](../icarus/operators/mix.py) was informed by [MetricLens](https://github.com/SidharthKriplani/metriclens/blob/051a474d2a95932cdbf8c132bb99c693b0e66dc1/src/metriclens/decomposition.py). We kept standard Python arithmetic and decline unmatched comparisons instead of assigning zero rates to absent segments.

### Use with a private assignment

Supply `data.mix` alone for a report. Choose `ctr` with clicks and impressions, `first_use_rate` with first_uses and visitors, or `cost_per_start` with starts and spend_usd. Use the same distinct segment keys under `before` and `after`. Only mark `complete` and `comparable` true after checking the source export, timing, event definitions and coverage. Use disjoint segments, stable identifiers and positive exposure. The report cannot verify the underlying export.

For an existing campaign, include the following kind of breakdown alongside the usual daily rows and expansion policy. Both weeks must reconcile to the daily totals. The comparison weights starts per dollar by the earlier spend shares and inverts the result to obtain cost per start.

```json
{
  "metric": "cost_per_start",
  "complete": true,
  "comparable": true,
  "before": {"A": {"starts": 70, "spend_usd": 140}, "B": {"starts": 140, "spend_usd": 560}},
  "after": {"A": {"starts": 224, "spend_usd": 560}, "B": {"starts": 28, "spend_usd": 140}}
}
```

Both the example and the positive control spend USD 700 for 210 starts in week one and USD 700 for 252 starts in week two. In the example both segments became more expensive. Restoring the original shares changes the apparent USD 2.78 per start to USD 4.17. The existing USD 100 daily cap holds. In the control the later starts are 84 and 168 at the original spending split. USD 2.78 holds up and the usual policy can consider USD 120. See the [paired test](../tests/test_operator_paid.py).

Deterioration at the original mix rules out an increase. Flat performance can qualify under the existing stability policy. An invalid breakdown holds the assignment. Without a breakdown only the original aggregate review runs and shifts can go undetected. No new specialist instructions are required.
