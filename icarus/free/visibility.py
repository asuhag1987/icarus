"""Evaluate saved answers locally. No API keys, external judge or account."""
import re
from unicodedata import normalize

from ..evidence import digest, need, nonempty, public_text
from ..operators.seo import _key

# Whole-word matching adapted from Daniel Shashko's MIT-licensed
# geo-aeo-tracker, lib/scoring.ts 4d1409f. Keep URLs separate from prose.
def _mentions(answer, terms):
    text = re.sub(r"(?i)\b(?:https?://|www\.)[^\s<>()]+", " ", answer)
    text = re.sub(r"(?i)(?<![\w@.-])(?:[\w.+-]+@)?(?:[\w-]+\.)+[a-z]{2,63}\b(?:[/#?][^\s<>()]*)?",
                  " ", text)
    text = normalize("NFC", " ".join(text.split())).casefold()
    for term in terms:
        literal = normalize("NFC", " ".join(term.split())).casefold()
        if re.search(r"(?<!\w)" + re.escape(literal) + r"(?!\w)", text):
            return True
    return False


def _host(domain):
    need(nonempty(domain) and not re.search(r"[/:?#@]", domain), "Use the target domain only.")
    return _key("https://" + domain)[0].removeprefix("www.")


def run(data):
    """Process one GEO/AEO-style report per question, retaining failures."""
    need(isinstance(data, dict) and data.keys() <= {
        "brand","aliases","domain","goal","question","captures","facts"}, "Check visibility fields.")
    domain = _host(data.get("domain"))
    aliases = data.get("aliases", [])
    need(isinstance(aliases, list) and len(aliases) <= 12, "Check brand aliases.")
    terms = [data.get("brand"), *aliases]
    need(all(nonempty(t) and len(t) <= 100 for t in terms), "Check the brand and aliases.")
    captures = data.get("captures")
    need(nonempty(data.get("goal")) and isinstance(captures, list) and captures,
         "Supply a goal and saved reports.")
    rows, evidence, reviews, seen = [], [], {}, set()
    for capture in captures:
        need(isinstance(capture,dict) and isinstance(capture.get("summary"),dict)
             and "prompt" in capture["summary"] and "results" in capture, "Check the capture format.")
        summary, results = capture["summary"], capture["results"]
        prompt, market = summary["prompt"], summary.get("country", "unknown")
        need(nonempty(prompt) and nonempty(market) and isinstance(results, list) and results
             and summary.get("brand", terms[0]) == terms[0], "Check the saved question and brand.")
        for entry in results:
            need(isinstance(entry,dict), "Supply one record per engine.")
            engine, status = entry.get("engine"), entry.get("status")
            need(nonempty(engine) and status in ("ok","empty","error"), "Check engine and status.")
            key = tuple(" ".join(v.casefold().split()) for v in (prompt, market, engine))
            need(key not in seen and len(seen) < 60, "Use up to 60 distinct question, market and engine combinations.")
            seen.add(key)
            row = dict(engine=engine, market=market, prompt=prompt, status=status)
            rows.append(row)
            if status != "ok":
                continue
            answer, urls = entry.get("answer"), entry.get("sources")
            need(nonempty(answer) and (urls is None or isinstance(urls, list)), "Check the answer and citations.")
            hosts = [_key(url)[0] for url in urls or []]
            count = entry.get("sourceCount", len(hosts))
            need(type(count) is int and count >= len(hosts), "Check the number of sources.")
            cited = any(h == domain or h.endswith("."+domain) for h in hosts)
            truncated = entry.get("truncated", answer.endswith("…"))
            need(type(truncated) is bool, "Check whether the answer is complete.")
            match = _mentions(answer, terms)
            row.update(mention=match if match or not truncated else None,
                       cited=cited if cited or (urls is not None and count == len(hosts)) else None)
            review = entry.get("review", {})
            need(isinstance(review,dict) and review.keys() <= {"claim","citation","quote"},
                 "Check review fields.")
            claim = review.get("claim", "unknown")
            support = review.get("citation", "absent" if urls == [] and count == 0 else "unknown")
            quote = review.get("quote", "")
            need(isinstance(quote, str) and len(quote) <= 500 and quote in answer
                 and (claim in ("omitted","unknown") or nonempty(quote))
                 and claim in ("accurate","wrong","omitted","unknown")
                 and support in ("supports","unrelated","absent","unknown")
                 and (support != "absent" or (urls == [] and count == 0))
                 and (support not in ("supports","unrelated") or hosts)
                 and not (truncated and claim == "omitted"), "Check the reviewed excerpt and citation.")
            sid = row["source_id"] = "S" + str(len(evidence)+1)
            reviews[sid] = dict(claim=claim, citation=support)
            # Synthetic IDs locate private records. Only a reviewed excerpt crosses into the brief.
            ref = digest([key, answer, urls])
            evidence.append(dict(url="https://capture.invalid/"+ref, market=market,
                claim=f"Saved {engine} response to {prompt!r}. Private record ID only. "
                      f"Prose match {row['mention']}, target host in sources {row['cited']}. "
                      f"Claim {claim}, citation {support}. Reviewed excerpt {quote!r}."))
    good = [row for row in rows if row["status"] == "ok"]
    report = dict(rows=rows, answered=len(good), failed=len(rows)-len(good))
    for field in ("mention","cited"):
        known = [r[field] for r in good if r[field] is not None]
        report[field] = dict(yes=sum(known), known=len(known), unknown=len(good)-len(known))
    if not good:
        return dict(report=report, brief=None)
    gaps = (f"Saved sample for {terms[0]} ({domain}). {len(good)} answers, {report['failed']} missing. "
            f"Prose matches {report['mention']}, target citations {report['cited']}. "
            "Matches do not establish accuracy. None means unknown. No population or market-share estimate.")
    facts = data.get("facts", [])
    need(isinstance(facts, list) and len(evidence)+len(facts) <= 60, "Use up to 60 records including public facts.")
    for fact in facts:
        need(isinstance(fact,dict) and nonempty(fact.get("claim")), "Supply reviewed public facts.")
        _key(fact.get("url"))
    job = dict(operator="ai_search", question=data.get("question", "Which claims need checking and how can we verify a correction?"),
               data=dict(gaps=gaps, measurements=reviews))
    return dict(report=public_text(report),
                brief=dict(goal=data["goal"], sources=evidence+facts, jobs=[job]))


def demo():
    summary = dict(prompt="Which tile estimator saves plans offline?", brand="Tile Finch", country="GB")
    results = [
        dict(engine="Sample A", status="ok", answer="Tile Finch requires a login.",
             sources=["https://help.tilefinch.example/login"],
             review=dict(claim="wrong", citation="unrelated", quote="requires a login")),
        dict(engine="Sample B", status="ok", answer="Try the calculator at https://tilefinch.example",
             sources=["https://tilefinch.example"], review=dict(claim="omitted",citation="unknown")),
        dict(engine="Sample C", status="error")]
    return dict(goal="Help people try the fictional tile estimator.", brand="Tile Finch",
                domain="tilefinch.example", aliases=["TileFinch"], captures=[dict(summary=summary, results=results)],
                facts=[dict(url="https://tilefinch.example/help", claim="The estimator saves locally without login.")])
