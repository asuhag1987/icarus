"""Offline checks of source-backed store text. Never upload or change the copy."""
import re
from unicodedata import normalize

from ..evidence import encode, need, nonempty

ID = "store_check"
DESCRIPTION = ("Check proposed iOS and Google Play text by locale. Supply listings with "
               "source_ids pointing to reviewed copy in the evidence. No store access.")
_FASTLANE = "https://github.com/fastlane/fastlane/blob/829cc2def8c4a52de050a46159e2d7f179c52074/"
_ASO = "https://github.com/appeeky/aso-skills/blob/ed3ede48e242866a85b9bb88c5bcdb1771cbc655/plugin/skills/"
SOURCES = (
    "https://github.com/coreyhaines31/marketingskills/blob/64d38bd2457a813a7c8db1f2f7d0a0cd87bdecb1/skills/aso/SKILL.md",
    _ASO + "metadata-optimization/SKILL.md", _ASO + "android-aso/SKILL.md",
    "https://github.com/vsolano9/metaproof/blob/f42bbdd1d8cdf46f1d472fd603341d37236b1601/src/keywords.ts",
    _FASTLANE + "deliver/lib/deliver/upload_metadata.rb", _FASTLANE + "supply/lib/supply.rb",
    "https://developer.apple.com/help/app-store-connect/reference/app-information/app-information/",
    "https://developer.apple.com/help/app-store-connect/reference/app-information/platform-version-information/",
    "https://developer.apple.com/app-store/product-page/",
    "https://support.google.com/googleplay/android-developer/answer/9859152",
    "https://support.google.com/googleplay/android-developer/answer/13393723",
)

_LIMITS = {
    "ios": dict(name=30, subtitle=30, keywords=100, description=4000, promotional_text=170),
    "play": dict(name=30, short_description=80, description=4000),
}
_RANK = re.compile(r"#\s*\d|\b(?:number one|app of the year|best of play|top \d+|guaranteed)\b", re.I)
_OFFER = re.compile(r"\b(?:free|discount|no ads)\b|\d+\s*%\s*off", re.I)


def _keywords(value, issues, notes):
    # Two different published Apple limits. Do not silently truncate a locale.
    size = len(value.encode("utf-8"))
    notes.append(f"keywords · {size}/100 UTF-8 bytes")
    if size > 100 and len(value) <= 100:
        issues.append("Keywords exceed the byte guide only. Check the App Store Connect "
                      "counter for this locale or shorten and recheck.")
    parts = value.split(",")
    if any(len(word.strip()) < 3 for word in parts):
        issues.append("Check empty or short keywords. App Store Connect help asks for 3+ characters each.")
    if any(term.strip() != term for term in parts):
        issues.append("Remove spaces around separating commas. Keep spaces inside phrases.")
    if len({normalize("NFC", term.strip()).casefold() for term in parts}) < len(parts):
        issues.append("Remove duplicate keyword phrases.")


def _inspect(row, claims):
    store = row["store"]
    limits = _LIMITS[store]
    need(row.keys() <= {*limits, "store", "locale", "source_ids"},
         "Check the text fields for this store. Play has no separate keyword field.")
    notes, issues, draft = [], [], {}
    for field, limit in limits.items():
        if field not in row and field in ("subtitle", "promotional_text"):
            continue
        value = row.get(field)
        if not nonempty(value):
            issues.append(f"{field} · supply reviewed text.")
            continue
        need(all(ch == "\n" or ch.isprintable() or ch in "\u200c\u200d" for ch in value),
             "Remove control characters from listing text.")
        if value.strip() != value or ("\n" in value and field != "description"):
            issues.append(f"{field} · trim outer whitespace and keep line breaks in descriptions only.")
        if not any("\n"+value+"\n" in claim for claim in claims):
            issues.append(f"{field} · cite the exact reviewed wording as a complete line or block.")
        count = len(value)
        notes.append(f"{field} · {count}/{limit} characters")
        if count > limit:
            issues.append(f"{field} · shorten by {count-limit} code points or verify the console counter.")
        if store == "ios" and field == "name" and count < 2:
            issues.append("Use an iOS name of at least two characters.")
        if field == "keywords":
            _keywords(value, issues, notes)
        text = normalize("NFKC", value)
        if _RANK.search(text) or (store == "play" and field != "description" and _OFFER.search(text)):
            issues.append(f"{field} · review ranking, guarantee or promotional language.")
        if re.search(r"<[^>]+>", text):
            issues.append(f"{field} · use plain text for this check.")
        if store == "play":
            field = {"name": "title", "description": "full_description"}.get(field, field)
        draft[field+".txt"] = value
    return notes, issues, draft


def run(brief, data, ask, *, edition=2):
    listings = data.get("listings", [])
    supported = data.get("supported_locales", {})
    need(isinstance(supported,dict) and all(store in ("ios","play") and isinstance(locales,list)
         and all(nonempty(loc) for loc in locales) for store,locales in supported.items()),
         "Check the supplied store locale lists.")
    need(data.keys() <= {"listings","supported_locales"} and isinstance(listings, list) and len(listings) <= 8,
         "Give up to eight localized store listings.")
    if not listings:
        return dict(challenge=True, finding="No proposed store text.",
                    work="Supply a store, locale, text and source IDs for the reviewed wording.",
                    source_ids=[], artifacts=[])
    evidence = {s["id"]: "\n"+s["claim"]+"\n" for s in brief["sources"]}
    seen, refs, held, artifacts = set(), set(), [], []
    for row in listings:
        need(isinstance(row, dict) and row.get("store") in ("ios", "play")
             and nonempty(row.get("locale"))
             and re.fullmatch(r"[A-Za-z]{2,3}(?:-[A-Za-z]{4})?(?:-[A-Za-z]{2}|-[0-9]{3})?", row["locale"]),
             "Use ios or play and a locale such as en-US or zh-Hant.")
        key = row["store"]+" / "+row["locale"]
        need(key.casefold() not in seen, "Check one variant per store and locale in each batch.")
        seen.add(key.casefold())
        ids = row.get("source_ids", [])
        need(isinstance(ids, list) and all(nonempty(i) and i in evidence for i in ids)
             and len(ids) == len(set(ids)), "Use distinct, visible source IDs for each listing.")
        refs.update(ids)
        notes, issues, draft = _inspect(row, [evidence[i] for i in ids])
        if row["store"] in supported and row["locale"] not in supported[row["store"]]:
            issues.append("Locale absent from the supplied store configuration. Check before export.")
        if edition >= 2 and row["store"] == "ios" and not issues:
            def words(value):
                return re.findall(r"[^\W_]+", normalize("NFKC", value).casefold())
            name = set(words(row["name"]))
            seen_words, repeated = set(), set()
            for word in words(row["keywords"]):
                if word in name or word in seen_words:
                    repeated.add(word)
                seen_words.add(word)
            if repeated:
                notes.append("Review repeated words in the name or keywords · "+", ".join(sorted(repeated)))
        if issues:
            held.append(key)
        artifacts.append(dict(title=key+(" · corrections" if issues else " · checks"),
                              body="\n".join(notes+issues)))
        if not issues:
            artifacts.append(dict(title=key+" · private text draft", body=encode(draft)))
    finding = f"{len(listings)-len(held)}/{len(listings)} listings cleared local text checks."
    if held:
        finding += " Held · " + ", ".join(held)
    review = ("Confirm locale support, native wording, product claims, rights, and console counters. "
              "Check that the first screenshot shows what a new user can actually try. "
              "Compare new first uses per listing visitor within the same store and locale after launch.")
    return dict(finding=finding, challenge=bool(held), source_ids=sorted(refs), artifacts=artifacts,
                work=("Resolve the field notes and recheck held listings separately. " if held else "")+review)
