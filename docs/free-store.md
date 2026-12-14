# Review store text and the first button offline

Run `python3 -m icarus.free store --demo`. The fictional input, report and brief sit together in the printed directory. One Play listing has its title and short description reversed. The iOS files survive, along with two independent writing assignments. The import makes no model calls, opens no images and sends nothing.

For a new product, adapt the example in `private/store.json`. Run `python3 -m icarus.free store private/store.json`. Use one goal, distinct public HTTPS evidence URLs and only the sections you need. Inspect the report before using the resulting brief with [crew work](../README.md#give-one-or-more-workers-a-job). Writer jobs use the existing host workflow. Each rejected item stays out of the brief.

| Section | What to supply | What reaches the team |
| --- | --- | --- |
| `listings` | Up to eight store and locale pairs. For each, give the review URL, proposed `files` and an independent `reviewed` snapshot of the same fields. Add `supported_locales` if the configured locales are known. | One [store_check](store_check.md) job per passing pair. The import compares exact filename and content, including omitted optional fields. Reimport after edits. |
| `store_copy` | Build URL, locale, observed product facts in `claim`, expected `button` label and the cropped label's OCR text in `ocr`. | The iOS writer sees matching build evidence and any passing iOS listing for that locale. The existing structured output checks for different screenshot lines and a shared name and subtitle. |
| `localization` | The same build fields in the target locale plus source `original`, candidate `invitation` and character `limit` up to 500. | The localization writer gets this build and candidate after the button, length and [placeholder checks](../icarus/pieces.py) pass. Check the final button again with the resulting translation. |

Use text values keyed by filename, for example `title.txt`, `short_description.txt` and `full_description.txt` for Play. Omit file terminators and preserve internal description breaks. Exclude personal details, links in copy, credentials, store reviewer files and unrelated text. The basic filters cannot guarantee redaction.

To obtain OCR locally, crop just the button from an authorized build. With [Tesseract](https://tesseract-ocr.github.io/tessdoc/Command-Line-Usage.html) installed, run `tesseract private/button.png stdout -l eng --psm 7` and supply its text. Select the appropriate installed language model. The comparison allows canonically equivalent Unicode and a final line ending. A mismatch warrants inspection. A match cannot establish that a button works, that the screenshot is current or that the language is natural. Check the flow on a device with a native speaker.

## What we tested

[Regression cases](../tests/test_free_store.py) use fictional products. Two valid colour-app packages and six defects gave the following pass or hold decisions.

| Check | Correct out of 8 | Misses |
| --- | ---: | --- |
| Required text present | 3 | All defects except the missing title |
| Plus field character limits | 4 | Byte overflow, stale text, swapped fields, omitted reviewed subtitle |
| Existing store specialist alone | 6 | Swapped fields and omitted reviewed subtitle |
| Specialist plus exact reviewed files | 8 | None on this set |

The limits comparison uses local code. We inspected [Fastlane deliver](https://github.com/fastlane/fastlane/blob/829cc2def8c4a52de050a46159e2d7f179c52074/deliver/lib/deliver/upload_metadata.rb), [supply](https://github.com/fastlane/fastlane/blob/829cc2def8c4a52de050a46159e2d7f179c52074/supply/lib/supply.rb) (MIT) and [Weblate's metadata reader](https://github.com/WeblateOrg/weblate/blob/40c0f0f9f134cfa7971272f799662e9040085c8d/weblate/formats/txt.py) (GPL-3.0-or-later). We reuse their [file conventions](https://docs.weblate.org/en/latest/formats/appstore.html). Neither service was run and no upstream code was copied.

[Tesseract 5.5.0](https://github.com/tesseract-ocr/tesseract/blob/5.5.0/src/tesseract.cpp) (Apache-2.0) actually ran locally on eight synthetic, clean button crops in DejaVu Sans at 36 points with the English model. Automatic and single-line modes both read all eight accurately. One sequential run took 6.3 and 5.7 seconds respectively, including process starts. Substring matching made 5/8 correct decisions. Exact matching made 8/8, catching changes such as “Save” to “Save colour”. Unit tests replay the recognized text. The specialist handoff uses simulated writer replies. No live store, native review, paid API, customer result or time saving was measured.
