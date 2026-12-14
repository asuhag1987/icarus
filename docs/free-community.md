# Find conversations and check which posts repeat

Run a fictional search and inspect the resulting `input.json`, `report.json` and `brief.json` together.

```sh
python3 -m icarus.free community --demo
python3 -m unittest discover -s tests -p 'test_free_community.py'
```

For a different approved export, use `python3 -m icarus.free community private/community.json`. The command searches locally and runs the existing eligibility and content checks. No accounts, network, models, scheduling or publication. Review the brief before using [direct work](../README.md#give-one-or-more-workers-a-job). A blocked search can still produce a useful report.

## Prepare the evidence

Use the demo as a template. Keep only public material approved for this purpose. Remove identities, private messages, attachments, URLs in text, credentials and unrelated fields first. The importer rejects extra message fields and some obvious identifiers. Free text still needs human redaction. A combined brief can expose all included sources to the social writer. Run snapshots separately if permissions differ.

Use `goal`, `as_of` (UTC day), `approved: true` and an explicit `exclude` list of opaque voice keys. Include `rooms`, `snapshots` or both. The input must fit Icarus’s 100,000-character public text check. Use plain canonical HTTPS evidence URLs without parameters. The report records the parsed input fingerprint. Source IDs map to one-based room and item positions such as `R2.3`, rule records such as `R2.rules`, or snapshot positions such as `P4`.

### Listening

Supply up to nine exports. Omit both `query` and `search` to review all current, eligible records in export order. Supply `query` to filter and rank by keyword. Each entry in `rooms` has a `platform`, an `export` object and a `review` map keyed by the item’s string ID. Use the reduced fields below. These are projections of saved data. Raw account dumps are unsuitable.

| Platform | Fields inside export | Extra room fields |
| --- | --- | --- |
| `reddit` | `data.children[].data` with `id`, `title`, `selftext` and Unix seconds `created_utc` | `venue` such as `r/Example` |
| `discord` | `messages[]` with `id`, `content` and timezone-aware `timestamp` | `venue` and exact `channel` such as `#showcase` |
| `google` | [Business Profile reviews](https://developers.google.com/my-business/reference/reviews/rest/v1alpha/locations.reviews) in `reviews[]` with `reviewId`, `comment` and `updateTime` | Listening only. The date is the last edit. Publication stays unknown. |

A complete fictional reviews file follows.

```json
{
  "goal": "Find repeated problems with printed maps.",
  "as_of": "2026-12-14", "approved": true, "exclude": [], "query": "fold map",
  "rooms": [{
    "platform": "google",
    "export": {"reviews": [{
      "reviewId": "a", "comment": "How do I fold this map without hiding the key?",
      "updateTime": "2026-12-13T12:00:00Z"
    }]},
    "review": {"a": {
      "url": "https://reviews.example/1", "voice": "v1", "origin": "o1",
      "status": "open", "theme": "fold lines"
    }}
  }]
}
```

Use consistent `v` and `o` numbers for people and original material across exports. Include known aliases under the same voice. Use `unreviewed` to search before classifying, `context` for solved or unrelated items, `withdrawn` for excluded records, and `open` with a reviewed theme for a verified unresolved need. The default age window is 30 days. Set `max_age_days` from 0 to 365. Only reviewed open matches reach listening, up to 60. Exclusions propagate through voices, origins, identical normalized text, page references and shared media before date or query filtering. This conservative grouping can join unrelated people who used identical wording. Unmarked paraphrases can still be counted twice.

### Room contributions

A reviewed story or conversation can inform an original contribution. Mark its Reddit or Discord review `"status": "discussion"` and add a [discussion placement](rooms.md#discussion) to the room. Use the full rule record in `placement.rules` as in the demo, replacing the demo's maker permission with verified participation permission. The first matching discussion supplies the audience context. An open request can supply context if there is no matching discussion. Discussion records never count as verified unmet needs. A `context` or `unreviewed` label alone cannot qualify a post.

For a promotional draft, use the demo's placement format. The first ranked open request in that room supplies the audience signal. Current rules, account eligibility, promotion, disclosure and link permission need independent review. Supply `prior_status` after moderation or removal. The worker checks again on the actual work date. Native Discord links are checked for server consistency. A matching server cannot establish the channel rules or posting rights.

### Content and social

Use up to 60 [post snapshots](patterns.md) with `url` and `published` in place of `source_id`. Use opaque voice keys for accounts. Supply the observed age in hours and views, verified `paid: false`, and a media identifier. Include misses. The command compares the most viewed example with the existing matched repeat check. Add `first_use` and `destination` for a trial proposal. Specify `owned_platform` matching the observations to request a dependent private social draft. Without an eligible repeat, that job is withheld. To explore an independent link-free idea, set `owned_intent` to `native` with `owned_platform`. This draft requires no winning format or trial URL. For a standalone assignment without an export use [owned social](social.md). Views establish neither trial starts nor new users.

## What the comparison found

The [offline tests](../tests/test_free_community.py) use fictional requests. Each cell shows verified open requests divided by all matches, before grouping repeated voices.

| Equal-input search | Fold map, 5 open among 7 | Press plate, 2 open among 3 |
| --- | --- | --- |
| Literal substring | 1/2 | 1/1 |
| SQLite, all terms | 3/4 | 2/2 |
| SQLite, English stemming | 4/6 | 2/3 |

The all-term search is the default. The demo selects `"search": "porter"` to find inflections. It also finds folded rock and misses a request phrased as “creased”. Four open map hits reduce to three evidence groups. In five batches of 100 local searches on the seven texts, median time per query including index creation was about 0.50 ms for exact terms and 0.72 ms for stemming, versus 0.0013 ms for literal matching. Preparation and review time are extra.

On seven organic clips the largest spike was a story with 800 views. Both unfold-first clips cleared the comparison thresholds at 165 and 154 views. Two scripted eight-clip follow-ups split one win each between the methods. The test checks a reversal and supplies no evidence of predictive superiority. Synthetic writer replies exercised both platforms, listening and the social handoff. No human quality comparison or live result is available.

## Tools checked

- Ran [SQLite FTS5](https://www.sqlite.org/fts5.html) in memory using SQLite 3.53.1. Inspected the [ranking code](https://github.com/sqlite/sqlite/blob/master/ext/fts5/fts5_aux.c), [Porter tests](https://github.com/sqlite/sqlite/blob/master/ext/fts5/test/fts5porter.test), [release history](https://sqlite.org/changes.html) and [public domain terms](https://github.com/sqlite/sqlite/blob/master/LICENSE.md). The existing [FOG checks](../icarus/operators/_fog.py) supply normalization and grouping under Apache 2.0.
- Inspected [OpenListen’s Reddit adapter](https://github.com/Paul-Taiwo/openlisten/blob/9e2dee05d3fcc7964987755f7376a15441aed758/packages/sources/src/reddit/createRedditAdapter.ts) ([MIT](https://github.com/Paul-Taiwo/openlisten/blob/main/LICENSE)) and [DiscordChatExporter’s JSON writer](https://github.com/Tyrrrz/DiscordChatExporter/blob/249c59864b73d0b3b46ac664d33d68479a34bc3d/DiscordChatExporter.Core/Exporting/JsonMessageWriter.cs), [export tests](https://github.com/Tyrrrz/DiscordChatExporter/blob/249c59864b73d0b3b46ac664d33d68479a34bc3d/DiscordChatExporter.Cli.Tests/Specs/JsonContentSpecs.cs) and [MIT license](https://github.com/Tyrrrz/DiscordChatExporter/blob/prime/License.txt). Neither collector was installed or run. Their live paths require separate authorization. This comparison covers offline retrieval only.
