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
