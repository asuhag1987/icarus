# Check observed AI answers

Run `python3 -m icarus.free visibility --demo`. The fictional case has one wrong answer, one omission and one failure. Both answers cite the target host, only one names the product in prose, and the reviewed citation in that answer is unrelated. Reporting a single visibility score would hide the problem.

For new work use `python3 -m icarus.free visibility private/check.json`. Supply a goal, brand, domain, optional aliases and saved captures. The question for the specialist and public `facts` are optional. Each fact needs an HTTPS URL and a reviewed claim. Use a separate batch for a later date.

```json
{
  "goal": "Verify how the fictional estimator is described.",
  "brand": "Tile Finch",
  "domain": "tilefinch.example",
  "captures": [{
    "summary": {"prompt": "Which tile estimator works offline?", "country": "GB"},
    "results": [{
      "engine": "fictional sample",
      "status": "ok",
      "answer": "Tile Finch requires a login.",
      "sources": ["https://help.tilefinch.example/login"],
      "review": {"claim": "wrong", "quote": "requires a login", "citation": "unrelated"}
    }]
  }],
  "facts": [{"url":"https://tilefinch.example/start","claim":"Plans save offline without login."}]
}
```

The input follows the [GEO/AEO Tracker report](https://github.com/danishashko/geo-aeo-tracker/blob/4d1409f66836696b73f64e8b58506f11e24e8843/lib/server/visibility.ts). Its normal collector uses Bright Data. Skip that dependency. Use approved saved responses, including full answers where possible. Attach another reviewed capture with `--capture`. Keep one response per question, engine and market. The adapter rejects duplicates. Failed attempts use status `error` or `empty`. If retrying separately, keep the previous report.

- Mentions use whole, case-insensitive terms in prose. Shared names can match the wrong entity. Unsegmented writing systems need separate review.
- Citations use listed HTTPS source hosts and subdomains. A missing source list is unknown. An empty list with zero sources is an observed absence. If `sourceCount` exceeds the visible list, absence is unknown. Mark incomplete text with `truncated: true`. A missing mention in incomplete text is unknown. Counts use known answers only. Calculate a sample fraction with `yes / known` when known is positive.
- A person can record an optional `review`. Claim values are `accurate`, `wrong`, `omitted` or `unknown`. Citation values are `supports`, `unrelated`, `absent` or `unknown`. Check the underlying citation directly. Accurate and wrong require a verbatim excerpt. The importer checks containment, not truth.
- Only the reviewed excerpt, question, labels, counts, public facts and private record references reach the writer. The `capture.invalid` URL is a local fingerprint. Preserve the input to reproduce it. Avoid personal information in questions and excerpts.

## What ran

The [test cases](../tests/test_free_visibility.py) measure visible prose matches on 12 fictional examples including accents, punctuation, wrapped text, addresses and longer words. Straight substring matching got 5 right, SQLite phrase search 7, the original [MIT matching function](https://github.com/danishashko/geo-aeo-tracker/blob/4d1409f66836696b73f64e8b58506f11e24e8843/lib/scoring.ts) 9 and the local adaptation 12. We ran the TypeScript scorer and its five tests using Node 24, then used its boundary and whitespace method with Unicode normalization and address removal. To repeat the original comparison, call `findMentions(answer, [brand]).length > 0` on each triple in `CASES` and compare with the third field. The [notice](../licenses/MIT-components.txt) covers the adaptation. These examples stress known failure modes and give no population accuracy estimate.

We also inspected [GEGO's citation proximity](https://github.com/AI2HU/gego/blob/c5e524773bf2bd15e3bf259966920fb492d6e404/internal/shared/brand_citation_proximity.go) (GPL-3.0), [Elmo's mention judge](https://github.com/elmohq/elmo/blob/6a179932c503acf700f1cc382b95de02c8a1d6a8/apps/worker/src/mention-judge/index.ts) (MIT) and [an OpenRouter-based tool](https://github.com/Open-Source-SEO-Tools/ai-visibility-tracker/blob/fad7d133841173002cd6b1edd947e9f5ffca034a/apps/web/src/services/geo/brand-extractor.ts) (AGPL-3.0). We did not run those systems. Proximity alone cannot establish support and a second model adds inference cost. The existing human-review fields remain in use.
