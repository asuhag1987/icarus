"""A bounded Responses session for one growth assignment."""
import os
import re
import time
from concurrent.futures import Future
from threading import Lock, Thread, current_thread, main_thread

from .evidence import Stop, encode, need, nonempty, public_text, valid_url
from .model import deadline, extract, official_client, validate

OUTPUT_TOKENS = 3000


def _receive(client, params, remaining):
    def send():
        response = client.responses.create(**params, timeout=remaining)
        return response.model_dump(mode="json")

    if current_thread() is main_thread():
        with deadline(remaining):
            return send()

    # Worker threads cannot set SIGALRM. Bound the wait even for a stalled
    # read, and keep late results away from the caller and its accounting.
    reply = Future()

    def worker():
        if reply.set_running_or_notify_cancel():
            try:
                reply.set_result(send())
            except Exception as exc:
                reply.set_exception(exc)

    Thread(target=worker, daemon=True).start()
    try:
        return reply.result(timeout=remaining)
    finally:
        reply.cancel()


def _check_sources(result, urls):
    sources = result.get("sources")
    need(isinstance(sources, list) and sources, "Research needs sources.")
    for source in sources:
        need(isinstance(source, dict) and valid_url(source.get("url")) in urls,
             "Unverified source in research response.")


class Provider:
    """After discovery only validated, public practice searches may use the web."""

    def __init__(self, model: str, *, max_calls=5, timeout=300, client_factory=official_client, prelaunch=False, allow_gaps=False):
        limit = 119 if prelaunch else 43
        need(type(max_calls) is int and 1 <= max_calls <= limit, f"Allow one to {limit} requests.")
        need(type(timeout) in (int, float) and 0 < timeout <= 600, "Invalid provider time limit.")
        need(nonempty(model) and re.fullmatch(r"[a-zA-Z0-9_.:-]{1,120}", model), "Invalid model name.")
        self._allow_gaps = prelaunch and allow_gaps
        self._model = public_text(model)
        self._max_calls = max_calls
        self._count = 0
        self._lock = Lock()
        self.calls = []
        key = os.getenv("OPENAI_API_KEY")
        need(nonempty(key), "No OPENAI_API_KEY in this environment. Keep keys out of chat.")
        try:
            self._client = client_factory(key)
        except Stop:
            raise
        except Exception:
            raise Stop("Could not initialize the provider. Check project settings.") from None
        self._end = time.monotonic() + timeout

    def request(self, stage: str, instructions: str, payload: dict, schema: dict,
                *, searches: int = 0) -> dict:
        need(nonempty(stage) and re.fullmatch(r"[A-Za-z0-9_-]{1,64}", stage), "Invalid stage.")
        need(nonempty(instructions) and isinstance(payload, dict)
             and isinstance(schema, dict) and schema.get("type") == "object", "Invalid request.")
        web = stage == "research"
        from . import practice
        skill_search = web and schema==practice.SCHEMA and practice.public_task(
            dict(stage=stage,instructions=instructions,payload=payload,schema=schema))
        limit = 5
        if web and type(searches) is int and searches > 5:
            from . import portfolio
            task = dict(stage=stage,instructions=instructions,payload=payload,schema=schema)
            if portfolio.public_task(task):
                limit = 10 if instructions == portfolio._SEARCH else 8
        need(type(searches) is int and (1 <= searches <= limit if web else searches == 0),
             "Check the research allowance.")
        if web:
            need(set(payload) == {"as_of", "assignment"} and all(map(nonempty, payload.values())),
                 "Research requires only the date and public assignment.")
        public_text({"stage": stage, "instructions": instructions, "payload": payload, "schema": schema})
        params = dict(model=self._model, store=False, instructions=instructions, input=encode(payload),
                      max_output_tokens=OUTPUT_TOKENS,
                      text={"format": {"type": "json_schema", "name": stage,
                                       "strict": True, "schema": schema}})
        if web:
            params.update(tools=[{"type": "web_search"}], tool_choice="required",
                          max_tool_calls=searches, include=["web_search_call.action.sources"])

        # Reserve before I/O. A failed or ambiguous request can still incur usage.
        with self._lock:
            need(self._count < self._max_calls, "Request allowance exhausted.")
            need(not web or self._count == 0 or skill_search, "Only approved public tasks may research.")
            remaining = self._end - time.monotonic()
            need(remaining > 0, "Time limit reached.")
            self._count += 1
            log = {"stage": stage, "state": "requested"}
            self.calls.append(log)
        try:
            raw = _receive(self._client, params, remaining)
        except Exception as exc:
            status = getattr(exc, "status_code", None)
            if type(status) is int and 400 <= status < 500:
                log["state"] = "rejected"
                raise Stop(f"Provider returned HTTP {status}. No retry.") from None
            log["state"] = "unconfirmed"
            raise Stop("Provider call failed or timed out. Usage may have accrued. No retry.") from None

        log["state"] = "received"
        try:
            result, urls = extract(raw, web, searches, log)
            need(time.monotonic() <= self._end, "Response arrived after time limit.")
            need(log["usage"].get("output_tokens", 0) <= OUTPUT_TOKENS, "Output cap exceeded.")
            validate(result, schema)
            if web:
                from .lab_sources import SCHEMA
                from .model import RESEARCH_SCHEMA
                if self._allow_gaps and schema==RESEARCH_SCHEMA and result["sources"]==[]:
                    need(nonempty(result["gaps"]), "Explain missing evidence.")
                elif skill_search and result.get("sources")==[]:
                    practice.validate_sources(result)
                elif schema==SCHEMA and result.get("sources")==[]:
                    from .lab_provider import _public_request
                    need(_public_request(dict(stage=stage,instructions=instructions,
                                              payload=payload,schema=schema)),
                         "Only a method search may report insufficient evidence.")
                else:
                    _check_sources(result, urls)
        except Stop:
            raise
        except (AttributeError, KeyError, TypeError, ValueError, OverflowError, RecursionError):
            raise Stop("Malformed provider response.") from None
        log["state"] = "parsed"
        return result
