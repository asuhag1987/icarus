"""Turn one Magister response into a private direct brief, without starting work."""
import argparse
from http.client import HTTPSConnection, HTTPException
import json
import math
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from urllib.parse import urlencode
from uuid import UUID

from .evidence import Stop, digest, encode, need, nonempty, read
from .work import prepare

DOCS = "https://magistermarketing.com/docs/api/endpoints/"
INVALID = "Unsupported or incomplete Magister response."
LIMIT = 2_000_000


def _domain(value):
    need(nonempty(value) and len(value) <= 253 and re.fullmatch(
        r"(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,63}", value), INVALID)
    return value.lower()


def _number(value, *, count=False):
    need((type(value) is int or not count and type(value) is float and math.isfinite(value))
         and value >= 0, INVALID)
    return value


def _search(data, gaps):
    keywords = "keywords" in data
    need(keywords != ("competitors" in data), INVALID)
    field = "keywords" if keywords else "competitors"
    rows = data[field]
    need(isinstance(rows, list) and rows, "No search observations to import.")
    selected = []
    facts = {field: selected}
    if not keywords or data.get("domain") is not None:
        facts["domain"] = _domain(data.get("domain"))
    if keywords:
        partial, failed = data.get("partial"), data.get("failed_sections")
        need(type(partial) is bool and isinstance(failed, list), INVALID)
        if partial or failed:
            gaps.append(f"Partial keyword coverage. Failed sections listed: {len(failed)}.")
        if data.get("broadened_seed"):
            gaps.append("Magister broadened the seed.")
        gaps.append("Demand bands and scores are estimates. Actual clicks and intent are unverified.")
    else:
        gaps.append("Search overlap alone cannot establish product rivalry or shared customers.")
        if data.get("note"):
            gaps.append("Provider note omitted. Check the original for qualifications.")
    if len(rows) > 10:
        gaps.append(f"Only the first 10 of {len(rows)} rows in provider order are shown.")
    for row in rows[:10]:
        need(isinstance(row, dict), INVALID)
        if keywords:
            term = row.get("keyword")
            need(nonempty(term) and re.fullmatch(r"[\w '+&?-]{1,200}", term), INVALID)
            item = dict(keyword=term, opportunity=_number(row.get("opportunity")))
            labels = ("source", "intent", "demand", "difficulty", "position")
        else:
            item = dict(domain=_domain(row.get("domain")), overlap=_number(row.get("overlap")))
            labels = ("standing", "search_reach")
        for label in labels:
            value = row.get(label)
            if label == "position" and type(value) in (int,float):
                item[label] = _number(value)
            elif value is not None:
                need(nonempty(value) and re.fullmatch(r"[a-zA-Z0-9_ +<>-]{1,40}", value), INVALID)
                item[label] = value
        selected.append(item)
    return ("keywords-research" if keywords else "competitors-discover"), facts


def _visibility(response, gaps):
    need(response.get("kind") == "ai_visibility_check" and response.get("status") == "succeeded"
         and nonempty(response.get("job_id")), "Expected a successful AI visibility job.")
    result = response.get("result")
    need(isinstance(result, dict), INVALID)
    facts = dict(domain=_domain(result.get("domain")),
                 answers=_number(result.get("answers"), count=True),
                 failed_answers=_number(result.get("failed_answers"), count=True))
    need(facts["answers"] > 0, "No AI answers to import.")
    for key in ("mention_rate", "citation_rate"):
        facts[key] = _number(result.get(key))
        need(facts[key] <= 100, INVALID)
    gaps.append("Aggregate rates for this sample only. Prompts, answers and citations omitted. "
                "Factual accuracy and reasons for mentions are unknown.")
    if facts["failed_answers"]:
        gaps.append("Some answers failed.")
    return "jobs-job-id", facts


def brief(task, response):
    """Return input to work.prepare, before it assigns source IDs."""
    need(isinstance(task, dict) and set(task) == {"goal", "question"}
         and all(nonempty(t) for t in task.values()), "Supply a goal and question.")
    need(isinstance(response, dict) and "error" not in response, INVALID)
    _number(response.get("credits_charged"))
    gaps = ["No independent verification, user arrivals or conversions measured here."]
    if "data" in response:
        need(nonempty(response.get("request_id")) and isinstance(response["data"], dict)
             and not {"job_id", "kind", "status", "result"}.intersection(response), INVALID)
        endpoint, facts = _search(response["data"], gaps)
        operator = "search_copy"
    else:
        endpoint, facts = _visibility(response, gaps)
        operator = "ai_search"
    need(not re.search(r"mm_live_|magistermarketing\.com/", encode([task, facts]), re.I),
         "Remove keys or report links before import.")
    claim = (f"Private Magister response (SHA-256 {digest(response)}). "
             "URL documents the format only. Selected provider fields follow.\n"
             + json.dumps(facts, ensure_ascii=False))
    spec = dict(goal=task["goal"], sources=[dict(url=DOCS+endpoint, claim=claim)],
                jobs=[dict(operator=operator, question=task["question"], data=dict(gaps=" ".join(gaps)))])
    prepare(spec)
    return spec


def _get_job(job):
    try:
        need(str(UUID(job)) == job.lower(), "Use a hyphenated job UUID.")
    except ValueError:
        raise Stop("Use a hyphenated job UUID.") from None
    response = _read("/v1/jobs/"+job)
    need(response.get("job_id") == job, "Unexpected job ID.")
    return response


def _examples(query):
    need(nonempty(query) and re.fullmatch(r"[\w +'-]{2,120}",query)
         and "mm_live_" not in query.lower(), "Use a short approved public topic without identifiers.")
    args = urlencode(dict(kind="ad",query=query,limit=10))
    response = _read("/v1/ad-examples?"+args)
    need("data" in response and _number(response.get("credits_charged")) == 0,
         "Unexpected ad examples envelope or charge. Review the account.")
    return response


def _read(path):
    key = os.environ.get("MAGISTER_API_KEY", "")
    need(re.fullmatch(r"[!-~]+", key), "Set MAGISTER_API_KEY with a read-only key.")
    conn = HTTPSConnection("api.magistermarketing.com", timeout=15)
    try:
        need(key not in path, "Remove private values from the public query.")
        conn.request("GET", path, headers={"Authorization": "Bearer "+key})
        reply = conn.getresponse()
        need(reply.status == 200, "Job read failed. No retry or redirect attempted.")
        raw = reply.read(LIMIT+1)
        need(len(raw) <= LIMIT, "Job response exceeds 2 MB.")
        response = json.loads(raw)
        need(isinstance(response, dict) and "error" not in response, INVALID)
        need(key not in encode(response) and "mm_live_" not in encode(response).lower(), "Unexpected credential in response.")
        return response
    finally:
        conn.close()


def main(argv=None, root=Path(".")):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("task", nargs="?")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("response", nargs="?")
    source.add_argument("--job", help="Read one existing AI visibility job by UUID over HTTPS")
    source.add_argument("--ad-examples", help="Send one approved public topic to the ad example library")
    args = parser.parse_args(argv)
    try:
        prefix = "magister-"
        if args.ad_examples is not None:
            need(args.task is None, "Keep the private task out of public search.")
            spec = _examples(args.ad_examples)
            prefix = "unreviewed-ads-"
        else:
            need(args.task is not None, "Supply a private task.")
            task = read(args.task)
            spec = brief(task, _get_job(args.job) if args.job is not None else read(args.response))
        folder = root/"private"
        folder.mkdir(mode=0o700, exist_ok=True)
        with NamedTemporaryFile("w", encoding="utf-8", dir=folder, prefix=prefix,
                                suffix=".json", delete=False) as out:
            out.write(encode(spec)+"\n")
        print(out.name)
    except Stop as exc:
        raise SystemExit(str(exc)) from None
    except (OSError, HTTPException, ValueError, RecursionError):
        raise SystemExit("Cannot read or save Magister input. Check connection, JSON and paths.") from None


if __name__ == "__main__":
    main()
