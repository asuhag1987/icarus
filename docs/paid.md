# Paid acquisition

The `paid` worker prepares an ad and a proposed campaign for review. It has no platform permissions. A hold still returns creative. It can start with just the brief and an empty data object. Supply a verified destination to complete the invitation. A platform is optional.

```json
{
  "platform": "Example feed",
  "destination": "https://example.org/try"
}
```

For a campaign already running, add its current `daily_cap_usd` and an array named `daily`. Each entry looks like `{"date":"2026-03-17","spend_usd":8,"starts":2}`. Supply one campaign, one consistent definition of a first use, and one reporting timezone matching the brief. Use unique dates within the 14 days immediately before the observation date. Use zero for measured zero and null for missing starts. Spending and caps are nonnegative USD amounts in whole cents.

The operator compares the last two complete seven-day windows. Incomplete coverage, unavailable cost per start, higher costs or delivery below budget block an increase above the current cap. Historical data without a cap produces a hold. Missing or zero available funds also produce a hold. The daily maximum times duration cannot exceed the available allocation. These are limits on a proposal. The operator never assumes account eligibility, publishes or spends money.

The worker adapts [LangChain's comparisons](https://github.com/langchain-ai/paid-media-agent/blob/7cc391c452657e438d3d5f37f52845eefec120c0/src/paid_media_agent/tools/compute.py), [pacing](https://github.com/langchain-ai/paid-media-agent/blob/7cc391c452657e438d3d5f37f52845eefec120c0/src/paid_media_agent/tools/summary.py) and [budget review](https://github.com/langchain-ai/paid-media-agent/blob/7cc391c452657e438d3d5f37f52845eefec120c0/workspace/skills/paid-media-wiki/bidding-and-budget.md). It uses stricter calendar coverage and the specific campaign's first uses. Before approving, confirm audience access, destination, commercial rights, actual platform settings and whether there is enough evidence to act.

The ad draft contains customer copy and the supplied link only. Production directions and first-use attribution checks are separate. Setup includes asset creation, configuration and verification within the available minutes. Missing destination or time also requires a hold.

A positive proposal separates the first amount at risk from a conditional balance. Pause at the first spending cap or the checkpoint day, whichever comes first. A one-day test uses half its ceiling rounded down to cents. The minimum number of verified starts is a proposed decision rule, never a forecast. Stop below the threshold. Hold on uncertain attribution or an unenforceable cap. Meeting the target allows a fresh approval request only. The worker prepares these instructions and cannot monitor or pause an account.
