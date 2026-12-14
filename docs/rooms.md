# Reddit and Discord

Run `python3 crew.py work --rooms-demo` to open an offline rehearsal. A fictional music tool gets a Sunday lesson for a subreddit and a bridge exercise for a Discord showcase. The worker withholds a prohibited pitch and a message where the channel name is the only evidence of permission. The [brief](../examples/rooms.json) and [recorded responses](../examples/rooms-answers.json) use a fixed review date.

## Find a place to contribute

Start with a public topic. Keep all private campaign information and names out of the question. Without a model, these commands print a public research request and make no network calls.

```sh
python3 -m icarus.scout reddit --public-topic "Adults practicing guitar rhythm"
python3 -m icarus.scout discord --public-topic "Adults practicing guitar rhythm"
```

A host can give only that request to a public researcher. Alternatively, adding `--model "$MODEL" --allow-calls 1` authorizes one billed provider request and up to five read-only web operations using the existing API setup. That route verifies returned URLs against provider search results. The researcher compares public evidence of a relevant need and the posting rules. It cannot sign in or join a server. Do not copy private conversations or identify members.

The API route saves evidence under `private/scouts/`. With two or more sources it also produces a worksheet. The operator checks the cited pages, chooses the placement and completes the worksheet privately. No result automatically sets access or permission.

## Prepare the post

Use `python3 crew.py work private/brief.json` with the [standard host or model workflow](../README.md#give-one-or-more-workers-a-job). In direct jobs use the following names. The underlying operator is `community` with `data.platform` set to `reddit` or `discord`.

| Job | Input | Result |
| --- | --- | --- |
| `reddit` | `venue` such as `r/GuitarSandbox` and optional `flair` | Titled discussion post or disclosed maker post |
| `reddit` with `thread` | Source ID for the active permitted thread in the same subreddit, no flair | One comment without a post title |
| `discord` | Server name in `venue` and exact `channel` such as `#showcase` | One message in that channel, without mentions or private messages |
| `community` with `posts` | [Public posts and exclusions](community.md) | Individually screened replies |

### Discussion

A conversation can be useful without a product demonstration. For example, the following Discord assignment could invite members to compare the sound of rain on different surfaces. Use this only when a disclosed contribution is permitted. The worker checks the rule quote, reviews fit and withholds pitches and redirects. It does not treat a response as a trial.

```json
{
  "intent": "discussion", "venue": "Field Notes", "channel": "#rain",
  "eligible": true, "participation": true, "promotion": false,
  "checked_on": "2026-12-14", "rules": "S1", "signal": "S2",
  "disclosure": "I built a field recorder."
}
```

For Reddit, use the subreddit in `venue` and omit `channel`. Give the exact rule allowing participation in S1 and public audience context in S2. Check account eligibility and permission on the work date. Only set `participation` true for this purpose. Keep links and destinations out of discussion drafts.

### Maker promotion

For the default promotional placement supply these fields in `data`.

- `rules` and `signal` identify separate sources, such as `S1` and `S2`. Give the exact applicable rule in the first claim and a de-identified account of the audience need in the second.
- `checked_on` records the UTC review date. Verify `eligible`, `promotion` and `links` for this account, location, time and format. Unknown permission holds the draft.
- `disclosure` is the truthful relationship wording for the actual sender. For a permitted link set `links` true and supply the HTTPS `destination`. For a disclosed, self-contained exercise when links are forbidden, set `links` false and omit `destination`. Both paths require explicit permission to contribute as a maker.

The writer sees only the chosen placement evidence and shared brief. Local checks validate a rule excerpt, the exact plain link and disclosure. A second review checks meaning and fit. Only the public text belongs in the community. Keep the source notes private. A review can miss a restriction. Recheck permissions and visibility before any approved action.

If a prior post is removed, filtered or pending, supply `prior_status` as `removed`, `filtered` or `pending`. This stops drafting and identifies what to check. This field is operator-supplied. No service monitors moderation events. Keep exposure, confirmed visits and first product actions separate. A missing count is unknown. The software never posts, signs into accounts, sends DMs or spends campaign funds.

[Reddit spam guidance](https://support.reddithelp.com/hc/en-us/articles/360043504051-Spam) · [Reddit eligibility](https://support.reddithelp.com/hc/en-us/articles/35317229808660-Post-Check-Poster-Eligibility-Guide) · [Discord community guidelines](https://discord.com/guidelines) · [Discord automation rules](https://support.discord.com/hc/en-us/articles/115002192352-Automated-User-Accounts-Self-Bots)
