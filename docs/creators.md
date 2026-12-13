# Creator partnerships

The `creators` operator privately compares supplied candidates, checks one quoted piece of evidence against the selected source and produces a proposed inquiry, creator brief and audience invitation. It can reject the batch. It never contacts anyone, books a placement, grants rights or spends money.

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

Include one row per creator and a distinct source for each, up to 20 at a time. Only `name` and `source_id` are required. Use an actual sample of the creator’s work as evidence and identify what the intended audience does there. Remove duplicates and reconcile all aliases and opt-outs before import. The operator excludes declared opt-outs and rejects repeated names, source IDs or contact routes. Give only public business routes. The route is supplied evidence and still requires verification.

Use `distribution: true` only when the quote actually includes a post to the creator's audience. False removes an asset-only quote from this distribution comparison. Missing or null leaves the placement unverified and suppresses cost per thousand. Production, distribution and advertising rights are distinct, as in the [paid creator guide](https://github.com/coreyhaines31/marketingskills/blob/64d38bd2457a813a7c8db1f2f7d0a0cd87bdecb1/skills/influencer-marketing/references/paid-ads-creator-program.md).

Use comparable recent post view counts and the all-in USD quote for one equivalent placement. Omit unknown terms. The example produces a median of 1,000 views and a scenario cost of $25 per thousand historical views. The largest sample is 50 times the median and pushes the average to 17,166.7. Three posts cannot establish future reach. New audience size, subscriber value and returns remain unknown. A quote over the supplied limit is excluded. For a content-only purchase omit historical distribution costs by leaving out views.

The audience invitation is the sole public-facing draft. It starts with a sponsorship disclosure. Verify that the relationship and all claims are accurate before any use. The inquiry, quote scenarios, usage permissions, filming directions and test plan are private. Use only a staged demo with fictional data. Review the footage for any sensitive information before release. Confirm rights and check attribution before proposing a repeat.

The only model call is `creator_review`. [InfluenceX creator scoring](https://github.com/oratis/influencex/blob/97d3bcc0c650d6702b6c92b1378a380a5617a04e/server/instagram-discovery.js#L41-L51) provides an optional topical discovery signal from unique matched tags and reaction totals. [Its CPM calculation](https://github.com/oratis/influencex/blob/97d3bcc0c650d6702b6c92b1378a380a5617a04e/server/roi-dashboard.js#L126-L135) is adapted to quoted scenarios. [Marketing Skills](https://github.com/coreyhaines31/marketingskills/blob/64d38bd2457a813a7c8db1f2f7d0a0cd87bdecb1/skills/influencer-marketing/SKILL.md) informs the fit review, personal inquiry and separation of placement from paid reuse.
