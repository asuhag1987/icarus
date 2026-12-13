# Competitor ad research

Assign `ad_research` to find an angle worth testing in one placement and market. It reads permitted, labeled snapshots offline. It does not collect ads, retrieve assets, call a model or contact a platform. No account or paid integration is needed for this comparison.

## Rehearse one assignment

This fictional brief uses 13 December 2026 as the review date. For a fresh run, move the observation dates with the review date. Save the brief privately and run `python3 crew.py work private/ad-example.json`.

```json
{
  "goal": "Help new visitors complete a first mix using samples on the page.",
  "sources": [
    {"url":"https://ads.example/a","market":"US","claim":"Orbit feed, North, plain offer A, observed Jan 1 and Dec 12."},
    {"url":"https://ads.example/b","market":"US","claim":"Orbit feed, North, result first B, observed Dec 1 and Dec 12."},
    {"url":"https://ads.example/c","market":"US","claim":"Orbit feed, West, result first C, observed Dec 1 and Dec 12."}
  ],
  "jobs": [{
    "operator": "ad_research",
    "question": "Which creative opening should we test?",
    "data": {
      "platform": "Orbit feed",
      "market": "US",
      "destination": "https://mix.example/try",
      "first_use": "complete a first mix",
      "ads": [
        {"source_id":"S1","advertiser":"North","family":"A","angle":"plain offer","first_seen":"2026-01-01","last_seen":"2026-12-12"},
        {"source_id":"S2","advertiser":"North","family":"B","angle":"result first","first_seen":"2026-12-01","last_seen":"2026-12-12"},
        {"source_id":"S3","advertiser":"West","family":"C","angle":"result first","first_seen":"2026-12-01","last_seen":"2026-12-12"}
      ]
    }
  }]
}
```

A longest-span rule picks S1 at 345 elapsed days. The worker proposes the opening seen in S2 and S3 because distinct advertisers used different creative families. The result is a hypothesis. A single ad seen months apart may have stopped and restarted. The sample says nothing about continuous delivery, competitor spend, results, or which opening will work here.

## Prepare comparable evidence

Use up to 60 ads from one defined sample. Include short-lived and unsuccessful examples when available. Use a distinct stable public source for each ad. Resolve advertiser aliases and label similar creative with the same family ID across the entire batch, including resellers, edits and translated variants. A family maps to one angle. Tag the structure before judging performance. The worker cannot inspect the media or verify the supplied labels. Unknown source market uses the job scope. An explicit conflicting market, missing observations or last observation more than 30 days old disqualifies the row. Use the same first and last date for a single sighting.

For each angle, the worker finds the largest set of examples in which each advertiser and each family appears at most once. Multiple variants from one advertiser and one shared asset across many advertisers cannot inflate this count. Distinct IDs still cannot prove independent production. A unique leader with two or more such examples can advance. A tie, thin evidence, or a missing trial link or event holds the next job. The thresholds are screening choices. They do not establish statistical significance.

For a private handoff, add two `paid` jobs, each with `"after": 1`, its own minutes, half the proposed budget and the same platform and destination. Request the proposed opening in one and the control in the other. Keep the rest of the creative identical. Review the pair, allocation, rights, experiment design and event collection before seeking separate authorization. The paid worker needs a writer. It cannot book or run a campaign.

## Source decisions

- [Marketing Skills competitor research](https://github.com/coreyhaines31/marketingskills/blob/64d38bd2457a813a7c8db1f2f7d0a0cd87bdecb1/skills/reverse-engineer-marketing/SKILL.md#L130) treats long-lived ads as leads. Its [creative guide](https://github.com/coreyhaines31/marketingskills/blob/64d38bd2457a813a7c8db1f2f7d0a0cd87bdecb1/skills/ad-creative/SKILL.md) distinguishes new concepts from iteration with actual results. The comparison retains the observation span and requests an original controlled test. [MIT license](https://github.com/coreyhaines31/marketingskills/blob/64d38bd2457a813a7c8db1f2f7d0a0cd87bdecb1/LICENSE).
- [AdDownloader field selection](https://github.com/Paularossi/AdDownloader/blob/a682599b2507262416a438e3933d1cae24252a73/AdDownloader/adlib_api.py) and [duration analysis](https://github.com/Paularossi/AdDownloader/blob/a682599b2507262416a438e3933d1cae24252a73/AdDownloader/analysis.py#L25-L54) separate creative data and delivery dates. Here the end of an observation window is explicit. An absent end date cannot silently become today. The upstream collector needs external access and its [issue 9](https://github.com/Paularossi/AdDownloader/issues/9) illustrates incomplete collection. [GPL-3.0 license](https://github.com/Paularossi/AdDownloader/blob/a682599b2507262416a438e3933d1cae24252a73/LICENSE.txt).

Both implementations were inspected. No upstream code or runtime is included. The matching algorithm and the trial handoff are local.
