"""Check selected Fastlane text files and cropped button OCR. Never open paths."""
import re
from unicodedata import normalize

from .. import operators, pieces, work
from ..evidence import Stop, need, nonempty, public_text
from ..operators import seo, store_check


def _public(text):
    need(isinstance(text, str) and not re.search(r"(?<!%)@|://|\d{8,}", text),
         "Remove links, contact details and identifiers from store text.")
    return text


def _locale(value):
    return nonempty(value) and re.fullmatch(r"[A-Za-z]{2,3}(?:-[A-Za-z]{4})?(?:-[A-Za-z]{2}|-[0-9]{3})?", value)


def _source(row, claim):
    url = row["url"]
    seo._key(url)
    need(not any(c in url for c in "@?#") and "excluded.invalid" not in url,
         "Use clean public evidence URLs without parameters.")
    locale = row["locale"]
    need(_locale(locale), "Supply one locale such as fr-CA.")
    return dict(url=url, market=locale, claim=_public(claim))


def _listing(row, supported, spec):
    need(isinstance(row, dict) and set(row) == {"url", "locale", "store", "files", "reviewed"}
         and row["store"] in ("ios", "play"), "Check the store, locale and reviewed files.")
    store, files, reviewed = row["store"], row["files"], row["reviewed"]
    aliases = {"name": "title", "description": "full_description"} if store == "play" else {}
    fields = {aliases.get(k, k)+".txt": k for k in store_check._LIMITS[store]}
    for batch in (files, reviewed):
        need(isinstance(batch, dict) and batch.keys() <= fields.keys(),
             "Select only public Fastlane text fields for this store.")
        for text in batch.values():
            _public(text)
    source = _source(row, "\n".join(reviewed[k] for k in fields if k in reviewed))
    need(nonempty(source["claim"]), "Supply the independently reviewed wording.")
    sid = f"S{len(spec['sources'])+1}"
    listing = dict(store=store, locale=row["locale"], source_ids=[sid],
                   **{fields[k]: value for k, value in files.items()})
    job = dict(operator="store_check", question="Check the reviewed store text for this locale.",
               data=dict(listings=[listing], supported_locales=supported))
    try:
        result = operators.perform("store_check", dict(sources=[dict(source, id=sid)],
                                   question=job["question"]), job["data"], None)
    except Stop as error:
        return dict(store=store, locale=row["locale"], ready=False, store_check_passed=False,
                    checks=str(error), changed_files=sorted(k for k in fields if files.get(k) != reviewed.get(k)))
    # A citation can contain both lines even when someone has switched the files.
    changed = sorted(k for k in fields if files.get(k) != reviewed.get(k))
    ready = not changed and not result["challenge"]
    if ready:
        spec["sources"].append(source)
        spec["jobs"].append(job)
    present = all(nonempty(files.get(k)) for k, field in fields.items()
                  if field not in ("subtitle", "promotional_text"))
    return dict(store=store, locale=row["locale"], ready=ready,
                all_required_present=present,
                present_and_fit=present and all(len(v) <= store_check._LIMITS[store][fields[k]]
                                               for k, v in files.items()),
                store_check_passed=not result["challenge"], changed_files=changed,
                checks=result["artifacts"][0]["body"])


def _writing(role, row, spec):
    keys = {"url", "locale", "claim", "button", "ocr"}
    if role == "localization":
        keys.update(("original", "limit", "invitation"))
    need(isinstance(row, dict) and set(row) == keys and nonempty(row["claim"])
         and nonempty(row["button"]) and row["button"].isprintable()
         and len(row["button"]) <= 100 and isinstance(row["ocr"], str),
         "Supply build facts, the expected button and its cropped OCR text.")
    source = _source(row, row["claim"])
    # Preserve case, accents and punctuation. Ignore only the text file terminator.
    observed = normalize("NFC", _public(row["ocr"]).removesuffix("\n").removesuffix("\r"))
    expected = normalize("NFC", _public(row["button"]))
    result = dict(locale=row["locale"], substring=expected in observed,
                  exact_button=expected == observed, holds=[])
    if not result["exact_button"]:
        result["holds"].append("Recheck the full button label on this build.")
    source["claim"] += "\nThe supplied OCR matches the button label “"+row["button"]+"”."
    production = dict(store="ios")
    question = "Which first screenshot line should we test in "+row["locale"]+"?"
    if role == "localization":
        production = {k: row[k] for k in ("locale", "original", "limit")}
        pieces.setup(role, production)
        _public(row["original"])
        text = _public(row["invitation"])
        need(text.isprintable() and len(text) <= 500, "Supply a short single-line invitation.")
        result["within_limit"] = nonempty(text) and len(text) <= row["limit"]
        if not result["within_limit"]:
            result["holds"].append("Check the translated invitation length.")
        try:
            result["placeholders_match"] = pieces._tokens(text) == pieces._tokens(row["original"])
        except Stop:
            result["placeholders_match"] = False
        if not result["placeholders_match"]:
            result["holds"].append("Check placeholder syntax, counts and order.")
        source["claim"] += "\nThe candidate invitation reads “"+text+"”."
        question = "How should the invitation read in "+row["locale"]+" for this build?"
    if not result["holds"]:
        spec["sources"].append(source)
        refs = [f"S{len(spec['sources'])}"]
        if role == "store_copy":
            for job in spec["jobs"]:
                for listing in job["data"].get("listings", []):
                    if listing["store"] == "ios" and listing["locale"] == row["locale"]:
                        refs.extend(listing["source_ids"])
        spec["jobs"].append(dict(operator=role, question=question, data=dict(
            source_ids=refs, production=production)))
    return result


def run(data):
    need(isinstance(data, dict) and nonempty(data.get("goal"))
         and set(data) <= {"goal", "listings", "supported_locales", "store_copy", "localization"},
         "Supply a goal and selected store evidence.")
    public_text(data)
    rows = data.get("listings", [])
    need(isinstance(rows, list) and len(rows) <= 8 and (rows or "supported_locales" not in data)
         and (rows or "store_copy" in data or "localization" in data),
         "Supply up to eight listings or a writing assignment.")
    spec = dict(goal=_public(data["goal"]), sources=[], jobs=[])
    supported = data.get("supported_locales", {})
    need(isinstance(supported, dict) and supported.keys() <= {"ios", "play"}
         and all(isinstance(locales, list) and all(map(_locale, locales)) for locales in supported.values()),
         "Supply only configured store locale codes.")
    checked = [_listing(row, supported, spec) for row in rows]
    need(len({(r["store"], r["locale"].casefold()) for r in checked}) == len(rows),
         "Supply one variant per store and locale.")
    report = dict(listings=checked)
    for role in ("store_copy", "localization"):
        if role in data:
            report[role] = _writing(role, data[role], spec)
    if spec["jobs"]:
        work.prepare(spec)
    return dict(report=report, brief=spec if spec["jobs"] else None)


def demo():
    ios = {"name.txt": "Swatch Desk", "subtitle.txt": "Count rows as you knit",
           "keywords.txt": "yarn,gauge,knitting", "description.txt": "Tap once after each row."}
    play = {"title.txt": "Swatch Desk", "short_description.txt": "Comptez vos rangs.",
            "full_description.txt": "Touchez le compteur après chaque rang."}
    return dict(
        goal="Help knitters count the first row of a swatch in a fictional app.",
        listings=[dict(url="https://swatch.example/ios", store="ios", locale="en-US",
                       files=ios, reviewed=ios.copy()),
                  dict(url="https://swatch.example/play", store="play", locale="fr-CA",
                       files={**play, "title.txt": play["short_description.txt"],
                              "short_description.txt": play["title.txt"]}, reviewed=play)],
        supported_locales={"ios": ["en-US"], "play": ["fr-CA"]},
        store_copy=dict(url="https://swatch.example/build", locale="en-US",
                        claim="Swatch Desk opens a row counter at zero. One tap adds a row.",
                        button="Start swatch", ocr="Start swatch\n"),
        localization=dict(url="https://swatch.example/build-fr", locale="fr-CA",
                          claim="The French build opens a manual counter. Each row needs a tap.",
                          button="Démarrer", ocr="Démarrer\n", limit=60,
                          original="Count the rows of {project}.",
                          invitation="Comptez les rangs de {project}."))
