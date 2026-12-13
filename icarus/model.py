"""Strict model boundaries, public source extraction and bounded provider calls."""
import json
import math
import signal
from contextlib import contextmanager
from threading import current_thread, main_thread

from .evidence import Stop, need, public_text


TEXT = {"type": "string"}


def record(**fields):
    return {"type": "object", "properties": fields, "required": list(fields),
            "additionalProperties": False}


def array(item):
    return {"type": "array", "items": item}


RESEARCH_SCHEMA = record(sources=array(record(url=TEXT, market=TEXT, claim=TEXT, published=TEXT)),
                         gaps=TEXT)


def validate(value, spec):
    if spec["type"] == "object":
        need(isinstance(value, dict) and set(value) == set(spec["properties"]), "Unexpected fields.")
        for k, s in spec["properties"].items():
            validate(value[k], s)
    elif spec["type"] == "array":
        need(isinstance(value, list), "Expected a list.")
        for item in value:
            validate(item, spec["items"])
    elif spec["type"] == "number":
        need(type(value) in (int, float) and math.isfinite(value), "Expected a number.")
    elif spec["type"] == "integer":
        need(type(value) is int, "Expected an integer.")
    elif spec["type"] == "boolean":
        need(type(value) is bool, "Expected a boolean.")
    elif spec["type"] == "string":
        need(isinstance(value, str), "Expected text.")
    else:
        raise Stop("Unsupported response type.")
    if "enum" in spec:
        need(value in spec["enum"], "Unexpected response value.")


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
            # A reference must come from the research tool, not from text annotations.
            if action.get("type") == "search":
                for source in action.get("sources") or []:
                    if isinstance(source, dict) and isinstance(source.get("url"), str):
                        urls.add(source["url"])
            elif action.get("type") in ("open_page", "find_in_page"):
                if isinstance(action.get("url"), str):
                    urls.add(action["url"])
        elif kind == "message":
            for c in item.get("content", []):
                need(c.get("type") != "refusal", "The model refused the request.")
                if c.get("type") == "output_text":
                    parts.append(c["text"])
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
