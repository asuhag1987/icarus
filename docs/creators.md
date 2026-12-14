# Creator partnerships

The `creators` operator privately compares supplied candidates, checks a quoted excerpt against the selected source and drafts an inquiry and creator brief. It can reject the batch. It never contacts anyone, books a placement, grants rights or spends money.

Set `route` beside `candidates` for the work you are considering. The [offline talent importer](free-talent.md) can also assemble these assignments from reviewed portfolios and itemized offers.

| Route | Candidate terms | What the proposal tests |
| --- | --- | --- |
| `production` | `distribution: false` | Can this person make the work? Review a sample and revision. No posting or public invitation is included. |
| `dedicated` | `dedicated_account: true` with `distribution` false or omitted | Can the work attract users on a dedicated account? Verify account control and posting permission. Disclose affiliation on the profile and in each post. |
| `placement` (default) | `distribution: true` | Can a placement on the creator's own account lead to first use? |

For production and dedicated accounts, use a source that describes the work. There is no requirement for a matching topic or established following. The worker omits supplied engagement and audience metrics from these comparisons. As in Corey Haines's [UGC creator guide](../references/marketing/ugc-creator-program.txt), a revision can reveal creative ability that a follower count cannot measure.

A fictional input for a brief whose S1 claim describes Rain Notes demonstrating weekly garden planning follows.

```json
{
  "candidates": [
    {
      "name": "Rain Notes",
      "source_id": "S1",
      "views": [500, 1000, 50000],
      "quote_usd": 25,
      "rights": "One organic post",
      "distribution": true,
      "contact": "Public business form on the creator profile",
      "tags": ["garden", "rain"],
      "likes": 91,
      "comments": 9,
      "opted_out": false
    }
  ]
}
```

Include one row per creator and a distinct source for each, up to 20 at a time. Only `name` and `source_id` are required. Remove duplicates and reconcile all aliases and opt-outs before import. The operator excludes declared opt-outs and rejects repeated names, source IDs or contact routes. Give only public business contact details and verify them before use.

Use the all-in `quote_usd` and itemize production, posting and usage fees in `rights`. Separate required uses in `required_uses` from the offer's `quoted_uses` for `repost`, `paid_reuse` or `creator_handle_ads`. The [paid creator guide](https://github.com/coreyhaines31/marketingskills/blob/64d38bd2457a813a7c8db1f2f7d0a0cd87bdecb1/skills/influencer-marketing/references/paid-ads-creator-program.md) discusses these distinctions. A quote for a different route is excluded. If the scope is missing, the direct worker can draft an inquiry and flags the missing confirmation.

For audience placements, use comparable recent post view counts and the all-in USD quote for one equivalent placement. Omit unknown terms. The example produces a median of 1,000 views and a scenario cost of $25 per thousand historical views. The largest sample is 50 times the median and pushes the average to 17,166.7. Three posts cannot establish future reach. New audience size, subscriber value and returns remain unknown. A quote over the supplied limit is excluded.

For posting assignments, the audience invitation is the sole public-facing draft. It starts with a sponsorship disclosure. Verify that the relationship and all claims are accurate before any use. The inquiry, quote scenarios, usage permissions, filming directions and test plan are private. Use only a staged demo with fictional data. Review the footage for any sensitive information before release. Confirm rights and check attribution before proposing a repeat.

The only model call is `creator_review`. [InfluenceX creator scoring](https://github.com/oratis/influencex/blob/97d3bcc0c650d6702b6c92b1378a380a5617a04e/server/instagram-discovery.js#L41-L51) provides an optional topical discovery signal from unique matched tags and reaction totals. [Its CPM calculation](https://github.com/oratis/influencex/blob/97d3bcc0c650d6702b6c92b1378a380a5617a04e/server/roi-dashboard.js#L126-L135) is adapted to quoted scenarios. [Marketing Skills](https://github.com/coreyhaines31/marketingskills/blob/64d38bd2457a813a7c8db1f2f7d0a0cd87bdecb1/skills/influencer-marketing/SKILL.md) informs the fit review, personal inquiry and separation of placement from paid reuse.
