# Scout creators and compare offers offline

Run `python3 -m icarus.free talent --demo` for a fictional woodworking example. Its private folder includes the editable input, report and proposed assignments. For a reviewed batch use `python3 -m icarus.free talent private/talent.json`. Inspect the report before using the brief. This step makes no model calls, contacts nobody and spends nothing.

## What to supply

Start from `input.json`. Give a `goal` and an explicit `exclude` array of blocked channel IDs, empty if reviewed and clear. Use only authorized material. Keep names, contacts, credentials, links and personal records out. For one platform at a time use stable, case-sensitive IDs. Keep the mapping private.

Choose a `route` for each comparison. For example, a creator with great comic timing in cooking videos might be able to make a language app memorable. A production review can consider that work without a single language video.

| Route | Evidence for scouting | Scope of a complete quote |
| --- | --- | --- |
| `production` | Reviewed `observation` of the work | `distribution: false`, asset and rights fees. Omit the posting fee or use a confirmed zero. |
| `dedicated` | Reviewed `observation` of the work | `dedicated_account: true`, asset, dedicated posting and rights fees. Leave `distribution` absent or false. |
| `placement` (default) | Matched public posts from the audience export | `distribution: true`, asset, creator placement and rights fees. |

A fictional production batch is enough to run both creator jobs.

```json
{
  "goal": "Help travelers try a fictional pronunciation tool.",
  "route": "production",
  "exclude": [],
  "cap_usd": 50,
  "required_uses": ["paid_reuse"],
  "profiles": {
    "a": {
      "observation": "A comic pause reveals a collapsed cake.",
      "quote": {
        "distribution": false,
        "asset_usd": 28,
        "rights_usd": 7,
        "quoted_uses": ["paid_reuse"]
      }
    }
  }
}
```

To compare a separate offer to post on a dedicated, openly affiliated account, change `route` to `dedicated`. In the quote, add `"dedicated_account": true` and `"placement_usd": 15`. The total changes from $35 to $50. The creator's personal account contributes no assumed reach in either case.

| Input | Interpretation |
| --- | --- |
| `entries` | Saved [yt-dlp video fields](https://github.com/yt-dlp/yt-dlp#output-template-examples) for comparable posts, including misses. Keep `id`, `channel_id`, `title`, `upload_date` and explicit `availability` of `public`. Optional fields are `tags`, `view_count`, `channel_follower_count`, `like_count` and `comment_count`. No download or live search. |
| `since`, `through`, `topics` | Inclusive UTC upload dates in YYYYMMDD and 1–20 phrases. Use comparable observation ages. Approximate dates and unequal maturity can distort the result. |
| `status`, `originals` | Map video IDs to reviewed `organic`, `paid` or `unknown` status. Unclassified posts stay unknown. Optionally map copies to an original media ID. Identical snapshots count once. Conflicts require reconciliation. Shared media groups are withheld to prevent a repost or paid copy from counting as independent evidence. |
| `profiles` | Optional map by channel or partner ID. Add `aliases`, `opted_out` and a short de-identified `observation` from reviewed work. Excluding one alias withholds the group from all jobs. Resolve overlapping profiles before import. |
| `profiles[id].quote` | A comparable offer with separate `asset_usd`, `placement_usd` when posting, `rights_usd` and `quoted_uses`. Enter zero only for confirmed zero charges. Use `required_uses` at the top level for `repost`, `paid_reuse` or `creator_handle_ads`. The hypothetical `cap_usd` defaults to zero. |
| `profiles[id].partner` | First-party aggregate `members`, `matched` and `existing` counts. Existing users are the known overlap within the matched subset. This comparison accepts a confirmed slot (`access` true) with `exclusive` false. No campaign authorization follows. Omit video fields entirely for partner-only analysis. |

## Reading the result

- **Portfolio scouting** uses the reviewed observation for every eligible profile in a production or dedicated account batch. It ignores audience exports and topics. The `portfolios` report records any missing terms. A creator can reach the scout without a quote.
- **Audience placement** searches titles and each tag separately with [SQLite FTS5](https://sqlite.org/fts5.html) ([public domain](https://sqlite.org/copyright.html)). Inspect the one-based matching and missed row numbers. The repeat comparison requires at least two matches, then ranks by share of comparable organic posts and match count. It preserves ties. Follower counts use the latest matching post. Missing matched views or reactions suppress the corresponding estimate. A phrase match cannot verify audience fit.
- **Creator deals** pass every complete, in-scope offer within the cap to the [creator worker](creators.md). The report shows the lowest price for that route. Verify channels, dates, rights and fees separately. This import omits contact routes, so a selected draft still has a verification blocker.
- **Partnerships** compare raw membership with the largest lower bound among eligible offers. Possible non-users range from matched minus existing to members minus existing. Neither number measures impressions or arrivals. The worker retains its existing comparison including [Marketing Skills](../references/marketing/partnership-types.txt) ([MIT](../references/marketing/LICENSE)).

`S` numbers identify local claims with placeholder URLs. `P` numbers refer to profile IDs sorted in ascending order, starting at one. Titles, channel IDs and raw tags stay out of the assignments. Limit a batch to 20 creators with up to 100 measured posts each and 60 partner offers. A report can contain a baseline winner unsuitable for a job.

## What we checked

The [tests](../tests/test_free_talent.py) hide the next ten posts for each of two fictional channels across three products. Of 30 posts on the selected channels, the repeat rule found 16 later topic matches, median matched views 14, followers 10 and InfluenceX 10. Median views won the sewing case. These are constructed counts, with no independent reviewer or evidence of acquisition. The six discovery scores matched the original [InfluenceX function](https://github.com/oratis/influencex/blob/97d3bcc0c650d6702b6c92b1378a380a5617a04e/server/instagram-discovery.js#L41-L51) on the same reaction totals and matched topic counts. The [MIT port](../licenses/MIT-components.txt) uses topic phrases in place of hashtags. The upstream [channel search](https://github.com/oratis/influencex/blob/97d3bcc0c650d6702b6c92b1378a380a5617a04e/server/youtube-discovery.js) needs API credentials.

In the demo the $25 asset buys no placement. The $80 offer clears the $90 cap until the required scope or price changes. The largest partner conflicts with the nonexclusive brief. Scripted replies exercise all three real workers and the private review step. Preparing the ten-row demo locally took about 3 ms per run across five batches of 50, excluding evidence collection, review and writing. No hosted database, model performance or live capture was tested. The [yt-dlp source](https://github.com/yt-dlp/yt-dlp#licensing) uses the Unlicense. This adapter reads its field format without bundling or executing yt-dlp.
