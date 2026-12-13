# Check localized store text

Use `store_check` when a writer has proposed listing copy. It compares the supplied fields with reviewed wording, checks text limits and separates the results by locale. It returns private drafts as filename and text pairs following Fastlane's conventions. It makes no model calls, writes no metadata files and has no publishing access.

## Fictional brief

Copy this example into a private brief and run `python3 crew.py work private/listings.json`. To keep corrections on one storefront from holding the other listing's downstream jobs, split the batch into separate jobs.

```json
{
  "goal": "Help a first-time musician try a practice beat.",
  "sources": [
    {"url":"https://music.example/english","claim":"Pulse Desk\nFind a steady beat\nrhythm,music practice\nTap four times to hear a click."},
    {"url":"https://music.example/spanish","claim":"Pulse Desk\nMarca el ritmo con cuatro toques.\nToca cuatro veces para escuchar el pulso."}
  ],
  "jobs": [{
    "operator":"store_check",
    "question":"Which text needs correction before a storefront preview?",
    "data":{"listings":[
      {"store":"ios","locale":"en-US","source_ids":["S1"],"name":"Pulse Desk",
       "subtitle":"Find a steady beat","keywords":"rhythm,music practice",
       "description":"Tap four times to hear a click."},
      {"store":"play","locale":"es-ES","source_ids":["S2"],"name":"Pulse Desk",
       "short_description":"Marca el ritmo con cuatro toques.",
       "description":"Toca cuatro veces para escuchar el pulso."}
    ]}
  }]
}
```

Supply up to eight unique store and locale pairs. Each field needs a complete line or contiguous block of lines from a cited source. Include only wording reviewed for public use. The check compares strings. It cannot verify that a source is true, that a translation is natural or that publication is authorized. For a new translation, obtain a native review of the wording before this step. A changed field needs fresh support.

## Checks

| Field | Apple iOS | Google Play |
| --- | --- | --- |
| name | 2–30 | Up to 30 |
| subtitle | Optional, up to 30 | Omit |
| short_description | Omit | Up to 80 |
| description | Up to 4,000 | Up to 4,000 |
| keywords | Check both 100 characters and 100 UTF-8 bytes | Omit |
| promotional_text | Optional, up to 170 | Omit |

For each iOS locale, exact words repeated in the app name and keywords, or across keyword phrases, receive an advisory note. The worker normalizes Unicode and case when comparing words. It preserves the text in the export. Review languages without whitespace boundaries separately.

[App Store Connect](https://developer.apple.com/help/app-store-connect/reference/app-information/platform-version-information/) describes keywords in bytes. [Apple product-page guidance](https://developer.apple.com/app-store/product-page/) describes them in characters. A string of 34 three-byte characters passes a character-only check and uses 102 bytes. The worker shows both counts and holds ambiguous cases for console verification. It never truncates the text or infers rejection. It flags short terms, empty terms, duplicate phrases and spaces around separating commas.

Ordinary counts use Python Unicode code points. A composed character, emoji sequence or combined accent can have a different displayed count. Check actual counters in both consoles. See [Apple name and subtitle rules](https://developer.apple.com/help/app-store-connect/reference/app-information/app-information/) and [Google text limits](https://support.google.com/googleplay/android-developer/answer/9859152).

The local check accepts plain text only. It flags a few ranking, guarantee and promotional patterns for review using [Google guidance](https://support.google.com/googleplay/android-developer/answer/13393723). These heuristics mainly cover English. They can miss a claim or flag innocent wording. A held listing returns field notes and counts without drafting substitute claims. Review locale availability, factual support, rights, images, other submission fields and the actual console preview separately. The check establishes neither store approval nor search demand.

## Comparison and reuse

* [Corey Haines's ASO guide](https://github.com/coreyhaines31/marketingskills/blob/64d38bd2457a813a7c8db1f2f7d0a0cd87bdecb1/skills/aso/SKILL.md) separates store fields and calls for specific edits. Its character-only interpretation of iOS keywords conflicts with the Connect help page.
* [Appeeky metadata](https://github.com/appeeky/aso-skills/blob/ed3ede48e242866a85b9bb88c5bcdb1771cbc655/plugin/skills/metadata-optimization/SKILL.md) and [Android guidance](https://github.com/appeeky/aso-skills/blob/ed3ede48e242866a85b9bb88c5bcdb1771cbc655/plugin/skills/android-aso/SKILL.md) informed the separate short description and keyword paths. Filling every character and repeating terms a fixed number of times are optional hypotheses.
* [Metaproof 0.6.1](https://github.com/vsolano9/metaproof/blob/f42bbdd1d8cdf46f1d472fd603341d37236b1601/src/count.ts) and its [keyword tests](https://github.com/vsolano9/metaproof/blob/f42bbdd1d8cdf46f1d472fd603341d37236b1601/src/keywords.test.ts) cover UTF-8 capacity and repeated terms. Its maintenance-only Node implementation targets iOS and includes grapheme counting. This Python check uses simpler counts and additionally checks source support and Play text.
* [Fastlane deliver](https://github.com/fastlane/fastlane/blob/829cc2def8c4a52de050a46159e2d7f179c52074/deliver/lib/deliver/upload_metadata.rb) and [supply](https://github.com/fastlane/fastlane/blob/829cc2def8c4a52de050a46159e2d7f179c52074/supply/lib/supply.rb) inform the field names. The draft map is a reference for reviewers. A complete release requires other files.

The pinned projects were inspected as MIT-licensed references. This implementation uses their methods and field conventions without copying or running their code.
