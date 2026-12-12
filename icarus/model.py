"""Strict model boundaries, public source extraction and bounded provider calls."""
import json
import os
import re
import time
import signal
from contextlib import contextmanager
from threading import current_thread, main_thread
from .brief import DISCOVERY, RESEARCH, SAFETY
from .evidence import (Stop, calculations, encode, need, nonempty, public_text,
                       valid_url, validate_sources)

TEXT = {"type": "string"}


def record(**fields):
    return {"type": "object", "properties": fields, "required": list(fields),
            "additionalProperties": False}


def array(item):
    return {"type": "array", "items": item}


RESEARCH_SCHEMA = record(sources=array(record(url=TEXT, market=TEXT, claim=TEXT, published=TEXT)),
                         gaps=TEXT)
DECISION_SCHEMA = record(decision=TEXT, option_id=TEXT, basis=TEXT, source_ids=array(TEXT),
                         alternative=TEXT, next_test=TEXT, creative=TEXT, cash=TEXT,
                         founder_time=TEXT, uncertainty=TEXT, reverse_if=TEXT, review=TEXT)


def validate(value, spec):
    if spec["type"] == "object":
        need(isinstance(value, dict) and set(value) == set(spec["properties"]), "Unexpected fields.")
        for k, s in spec["properties"].items():
            validate(value[k], s)
    elif spec["type"] == "array":
        need(isinstance(value, list), "Expected a list.")
        for item in value:
            validate(item, spec["items"])
    else:
        need(isinstance(value, str), "Expected text.")


def check_decision(answer, case):
    public_text(answer)
    validate(answer, DECISION_SCHEMA)
    for k, v in answer.items():
        if k not in ("creative", "option_id", "source_ids"):
            need(nonempty(v), "Missing decision field: " + k)
        if isinstance(v, str):
            need(not re.search(r"(?i)https?://|www[.]", v), "Cite sources by ID only.")
    ids = validate_sources(case.get("sources", []))
    refs = set(answer["source_ids"])
    need(refs <= ids and (not ids or refs), "Missing or unknown source reference.")
    rows = calculations(case)
    if answer["option_id"]:
        need(any(r["id"] == answer["option_id"] and r["fits_limits"] for r in rows),
             "Selected option is missing or exceeds the released limits.")
    return answer


def extract(raw, web, cap, log):
    """Accept only completed responses and links returned by the hosted tool."""
    output = raw.get("output") or []
    calls = [item for item in output if item.get("type") == "web_search_call"]
    log["search_calls"] = len(calls)
    log["usage"] = {k: v for k, v in (raw.get("usage") or {}).items()
                    if k in ("input_tokens", "output_tokens", "total_tokens") and type(v) is int}
    need(raw.get("status") == "completed", "Model response incomplete or failed.")
    need(len(calls) <= cap, "Search call allowance exceeded.")
    need(not web or calls, "Research did not search.")
    urls, parts = set(), []
    for item in output:
        kind = item.get("type")
        if kind == "web_search_call":
            need(web and item.get("status") == "completed", "Search failed or not permitted.")
            action = item.get("action") or {}
            urls.update(s.get("url") for s in (action.get("sources") or []) if isinstance(s, dict))
            if action.get("type") in ("open_page", "find_in_page"):
                urls.add(action.get("url"))
        elif kind == "message":
            for c in item.get("content", []):
                need(c.get("type") != "refusal", "The model refused the request.")
                if c.get("type") == "output_text":
                    parts.append(c["text"])
                    urls.update(a.get("url") for a in c.get("annotations", [])
                                if a.get("type") == "url_citation")
        else:
            need(kind == "reasoning", "Unexpected tool or output.")
    need(len(parts) == 1, "Expected one complete structured response.")
    return public_text(json.loads(parts[0])), urls


@contextmanager
def deadline(seconds):
    """On the command line, enforce the entire request deadline even on slow reads."""
    if current_thread() is not main_thread() or signal.getitimer(signal.ITIMER_REAL)[0]:
        yield  # Embedded use still has the SDK timeout and post-response check.
        return
    def expired(*_):
        raise TimeoutError("Request deadline exceeded")
    old = signal.signal(signal.SIGALRM, expired)
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, old)


def official_client(key):
    try:
        from openai import OpenAI
    except ImportError:
        raise Stop("Live mode requires the official openai package. See README.") from None
    return OpenAI(api_key=key, base_url="https://api.openai.com/v1", max_retries=0)


class Live:
    def __init__(self, args, log, client_factory=official_client):
        need(args.allow_calls == (2 if args.command == "discover" else 1),
             "Set --allow-calls explicitly to 2 for discovery or 1 for a decision.")
        key = os.getenv("OPENAI_API_KEY")
        need(key, "No OPENAI_API_KEY in this environment. Keep keys out of chat.")
        self.client = client_factory(key)
        self.args, self.log = args, log
        self.deadline = time.monotonic() + args.timeout

    def ask(self, instructions, payload, web=False):
        a = self.args
        need(len(self.log) < a.allow_calls, "Call allowance exhausted.")
        need(not web or a.command == "discover", "Search disabled.")
        schema = RESEARCH_SCHEMA if web else DECISION_SCHEMA
        params = dict(model=a.model, store=False, instructions=instructions, input=encode(payload),
                      max_output_tokens=a.output_tokens,
                      text={"format": {"type": "json_schema", "name": "evidence" if web else "decision",
                                       "strict": True, "schema": schema}})
        if web:
            params.update(tools=[{"type": "web_search"}], tool_choice="required",
                          max_tool_calls=a.searches, include=["web_search_call.action.sources"])
        log = {"phase": "discovery" if web else "decision", "state": "requested"}
        remaining = self.deadline - time.monotonic()
        need(remaining > 0, "Time limit reached.")
        self.log.append(log)
        try:
            with deadline(remaining):
                response = self.client.responses.create(**params, timeout=remaining)
                raw = response.model_dump(mode="json")
        except Exception as exc:
            status = getattr(exc, "status_code", None)
            if type(status) is int and 400 <= status < 500:
                log["state"] = "rejected"
                hint = {401: "Check your API key.", 403: "Check project and model access.",
                        404: "Check model availability.", 429: "Check usage or rate limits.",
                        400: "Check model and request compatibility."}.get(status, "Check project settings.")
                raise Stop(f"Provider returned HTTP {status}. {hint} No retry.") from None
            log["state"] = "unconfirmed"
            raise Stop("Provider call failed or timed out. Usage may have accrued. No automatic retry.") from None
        log["state"] = "received"
        result, urls = extract(raw, web, a.searches if web else 0, log)
        need(time.monotonic() <= self.deadline, "Response arrived after time limit.")
        need(log["usage"].get("output_tokens", 0) <= a.output_tokens, "Output cap exceeded.")
        validate(result, schema)
        log["state"] = "parsed"
        return result, urls

    def discover(self, now, question=DISCOVERY):
        data, verified = self.ask(RESEARCH + "\n" + SAFETY,
                                  {"as_of": now, "assignment": question}, web=True)
        sources = []
        for source in data["sources"]:
            need(valid_url(source["url"]) in verified, "Unverified source in research response.")
            need(all(nonempty(v) for v in source.values()), "Incomplete source metadata.")
            sources.append(dict(source, id=f"S{len(sources)+1}"))
        need(sources and nonempty(data["gaps"]), "Discovery needs evidence and limitations.")
        validate_sources(sources)
        return {"id": "discovery", "task": question, "facts": "Use only these public research notes.",
                "sources": sources, "observed_at": now, "gaps": data["gaps"]}
