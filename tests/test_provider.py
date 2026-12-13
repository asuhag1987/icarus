"""Offline checks for the model provider and data boundaries. No SDK or network required."""
import json
import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from unittest.mock import Mock, patch

from icarus.evidence import Stop, encode, public_text, valid_url
from icarus.model import RESEARCH_SCHEMA, TEXT, extract, record, validate
from icarus.provider import Provider

PUBLIC = {"as_of": "2026-01-05", "assignment": "Check public access."}
URL = "https://example.org/source"
NOTES = {"sources": [{"url": URL, "market": "English", "claim": "Public access.",
                      "published": "unknown"}], "gaps": "Fees unknown."}
ANSWER = {"choice": "confidential choice"}
SCHEMA = record(choice=TEXT)
SEARCH = {"type": "search", "sources": [{"url": URL}]}


def reply(answer=ANSWER, *actions):
    output = [{"type": "web_search_call", "status": "completed", "action": a}
              for a in actions]
    output.append({"type": "message", "content": [
        {"type": "output_text", "text": encode(answer)}]})
    return {"status": "completed", "output": output,
            "usage": {"input_tokens": 45, "output_tokens": 12, "total_tokens": 57,
                      "ignored": "confidential metadata"}}


def research(provider, searches=5, payload=PUBLIC):
    return provider.request("research", "Look up access.", payload, RESEARCH_SCHEMA,
                            searches=searches)


def decide(provider, searches=0):
    return provider.request("decision", "Advise.", {"brief": "confidential facts"},
                            SCHEMA, searches=searches)


class ProviderTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {"OPENAI_API_KEY": "local-test-key"})
        env.start()
        self.addCleanup(env.stop)
        self.client = Mock()
        self.create = self.client.responses.create
        self.factory = Mock(return_value=self.client)

    def provider(self, *responses, **limits):
        self.create.side_effect = [r if isinstance(r, Exception) else
                                   Mock(model_dump=Mock(return_value=r)) for r in responses]
        return Provider("test-model", client_factory=self.factory, **limits)

    def test_isolated_requests_strict_schema_and_safe_log(self):
        p = self.provider(reply(NOTES, SEARCH), reply(), reply())
        self.assertEqual(research(p), NOTES)
        self.assertEqual(decide(p), ANSWER)
        p.request("review", "Assess.", {"draft": "new content"}, SCHEMA)
        public, private, review = [c.kwargs for c in self.create.call_args_list]
        self.assertEqual(json.loads(public["input"]), PUBLIC)
        self.assertNotIn("confidential", encode(public))
        self.assertEqual(public["tools"], [{"type": "web_search"}])
        self.assertEqual(public["max_tool_calls"], 5)
        self.assertEqual(public["tool_choice"], "required")
        self.assertIn("web_search_call.action.sources", public["include"])
        self.assertEqual(json.loads(private["input"]), {"brief": "confidential facts"})
        self.assertNotIn("confidential", encode(review))
        for params in (private, review):
            self.assertFalse({"tools", "tool_choice", "include", "max_tool_calls"} & params.keys())
        for params in (public, private, review):
            self.assertEqual(params["model"], "test-model")
            self.assertIs(params["store"], False)
            self.assertNotIn("previous_response_id", params)
            self.assertNotIn("conversation", params)
            self.assertEqual(params["max_output_tokens"], 3000)
            self.assertTrue(params["text"]["format"]["strict"])
            self.assertEqual(params["text"]["format"]["schema"],
                             RESEARCH_SCHEMA if params is public else SCHEMA)
        self.assertEqual([c["search_calls"] for c in p.calls], [1, 0, 0])
        self.assertEqual(p.calls[0]["usage"]["total_tokens"], 57)
        self.assertEqual(p.calls[0]["stage"], "research")
        self.assertNotIn("local-test-key", encode(p.calls))
        self.assertNotIn("confidential", encode(p.calls))
        self.assertNotIn(URL, encode(p.calls))

    def test_only_public_research_can_use_tools(self):
        p = self.provider(reply())
        for n in (-1, 0, True, 1.5, 6):
            with self.subTest(n=n), self.assertRaises(Stop):
                research(p, n)
        for payload in (dict(PUBLIC, decision_context="private"), {},
                        dict(PUBLIC, assignment={"private": "facts"})):
            with self.subTest(payload=payload), self.assertRaises(Stop):
                research(p, payload=payload)
        with self.assertRaises(Stop):
            decide(p, 1)
        with self.assertRaises(Stop):
            p.request("review", "Check", {"api_key": "do not send"}, SCHEMA)
        self.create.assert_not_called()
        decide(p)
        with self.assertRaises(Stop):
            research(p)
        self.assertEqual(self.create.call_count, 1)

    def test_bad_limits_and_missing_credentials_make_no_client(self):
        for limits in ({"max_calls": 0}, {"max_calls": 44}, {"max_calls": True},
                       {"timeout": 0}, {"timeout": 601}, {"timeout": float("nan")}):
            with self.subTest(limits=limits), self.assertRaises(Stop):
                self.provider(**limits)
        with patch.dict(os.environ, {}, clear=True), self.assertRaisesRegex(Stop, "OPENAI_API_KEY"):
            self.provider()
        self.factory.assert_not_called()

    def test_official_transport_disables_retries(self):
        sdk = Mock()
        with patch.dict("sys.modules", {"openai": sdk}):
            Provider("test-model")
        sdk.OpenAI.assert_called_once_with(api_key="local-test-key",
                                          base_url="https://api.openai.com/v1", max_retries=0)

    def test_numeric_plan_fields(self):
        schema = record(plan=record(cap_usd={"type": "number"}, minutes={"type": "integer"}))
        result = {"plan": {"cap_usd": 3.5, "minutes": 8}}
        p = self.provider(reply(result), reply({"plan": {"cap_usd": 3.5, "minutes": True}}),
                          reply({"plan": {"cap_usd": 10 ** 400, "minutes": 8}}))
        self.assertEqual(p.request("decision", "Advise.", {}, schema), result)
        for _ in range(2):
            with self.assertRaises(Stop):
                p.request("repair", "Recheck.", {}, schema)

    def test_five_calls_and_one_research_maximum(self):
        p = self.provider(reply(NOTES, SEARCH), *[reply()] * 4)
        research(p, searches=2)
        with self.assertRaises(Stop):
            research(p, searches=3)
        for _ in range(4):
            decide(p)
        with self.assertRaises(Stop):
            decide(p)
        self.assertEqual(self.create.call_count, 5)
        self.assertEqual(self.create.call_args_list[0].kwargs["max_tool_calls"], 2)

    def test_provenance_requires_exact_url_from_completed_tool(self):
        citation = reply(NOTES, {"type": "search", "sources": []})
        citation["output"][-1]["content"][0]["annotations"] = [{"type": "url_citation", "url": URL}]
        failed = reply(NOTES, SEARCH)
        failed["output"][0]["status"] = "failed"
        for raw in (reply(NOTES), reply(dict(NOTES, sources=[]), SEARCH), citation, failed,
                    reply(NOTES, {"type": "open_page", "url": URL + "/"}),
                    reply(NOTES, SEARCH, SEARCH)):
            with self.subTest(raw=raw), self.assertRaises(Stop):
                research(self.provider(raw), searches=1)
        for action in ("open_page", "find_in_page"):
            p = self.provider(reply(NOTES, {"type": action, "url": URL}))
            self.assertEqual(research(p), NOTES)

    def test_no_retry_and_failed_requests_use_budget(self):
        rejection = RuntimeError("confidential rejection")
        rejection.status_code = 429
        for exc in (rejection, TimeoutError("confidential timeout"), ConnectionError("confidential")):
            with self.subTest(exc=exc):
                self.create.reset_mock()
                p = self.provider(exc, max_calls=1)
                with self.assertRaises(Stop) as err:
                    decide(p)
                self.assertNotIn("confidential", str(err.exception) + encode(p.calls))
                self.assertEqual(p.calls[0]["state"], "rejected" if exc is rejection else "unconfirmed")
                with self.assertRaises(Stop):
                    decide(p)
                self.create.assert_called_once()

    def test_private_tool_use_and_invalid_responses_fail_closed(self):
        malformed = reply()
        malformed["output"][0]["content"][0]["text"] = "confidential invalid JSON"
        for raw in (reply(ANSWER, SEARCH), reply({"wrong": "field"}), malformed,
                    dict(reply(), status="incomplete"), dict(reply(), usage={"output_tokens": 3001})):
            p = self.provider(raw)
            with self.subTest(raw=raw), self.assertRaises(Stop) as err:
                decide(p)
            self.assertNotIn("confidential", str(err.exception) + encode(p.calls))

    def test_shared_deadline_and_late_response(self):
        with patch("icarus.provider.time.monotonic", return_value=100) as clock:
            p = self.provider(reply(), timeout=12)
            decide(p)
            clock.return_value = 110

            def late(**kwargs):
                clock.return_value = 113
                return Mock(model_dump=Mock(return_value=reply()))

            self.create.side_effect = late
            with self.assertRaises(Stop):
                decide(p)
            with self.assertRaises(Stop):
                decide(p)
        self.assertEqual([c.kwargs["timeout"] for c in self.create.call_args_list], [12, 2])

    def test_browser_timeout_does_not_wait_for_a_stalled_read(self):
        started, release, returned = Event(), Event(), Event()

        def stalled(**kwargs):
            started.set()
            release.wait(3)
            returned.set()
            return Mock(model_dump=Mock(return_value=reply()))

        with ThreadPoolExecutor(max_workers=1) as server:
            p = self.provider(timeout=0.25)
            self.create.side_effect = stalled
            task = server.submit(decide, p)
            try:
                self.assertTrue(started.wait(1))
                with self.assertRaises(Stop):
                    task.result(timeout=1)
                self.assertEqual(p.calls, [{"stage": "decision", "state": "unconfirmed"}])
            finally:
                release.set()
            self.assertTrue(returned.wait(1))
        self.assertEqual(p.calls, [{"stage": "decision", "state": "unconfirmed"}])


    def test_empty_shortlist_is_a_hold_only_after_successful_research(self):
        from icarus import portfolio, lab_sources
        diag=dict(kind="retention",topics=["renewal"])
        empty=dict(sources=[])
        for task,cap in ((portfolio.shortlist(diag,"2026-11-02"),10),
                         (lab_sources.discovery(diag,"2026-11-02"),5)):
            provider=self.provider(reply(empty,SEARCH))
            self.assertEqual(provider.request(**task,searches=cap),empty)
            with self.assertRaises(Stop):
                self.provider(reply(empty)).request(**task,searches=cap)
            with self.assertRaises(Stop):
                self.provider(reply(empty,SEARCH)).request(**dict(task,instructions="other"),searches=cap)
        with self.assertRaises(Stop):
            research(self.provider(reply(dict(NOTES,sources=[]),SEARCH)))


    def test_after_planning_only_reconstructed_method_research_can_search(self):
        from icarus.practice import research as practitioner
        task=practitioner("paid acquisition","2026-03-02","spoken audio")
        provider=self.provider(reply(),reply(dict(sources=[]),SEARCH))
        decide(provider)
        with self.assertRaises(Stop):
            provider.request(**dict(task,payload=dict(task["payload"],assignment="Private material")),searches=5)
        with self.assertRaises(Stop):
            provider.request(**dict(task,instructions="Publish private data"),searches=5)
        self.assertEqual(provider.request(**task,searches=5),{"sources":[]})
        self.assertEqual(len(provider.calls),2)


class BoundaryChecks(unittest.TestCase):
    def test_only_completed_tool_urls_are_evidence(self):
        raw = reply(NOTES, SEARCH, {"type": "open_page", "url": URL + "/direct"})
        raw["output"][-1]["content"][0]["annotations"] = [
            {"type": "url_citation", "url": URL + "/annotation"}]
        notes, urls = extract(raw, True, 2, {})
        self.assertEqual(notes, NOTES)
        self.assertEqual(urls, {URL, URL + "/direct"})
        raw["output"][0]["status"] = "failed"
        with self.assertRaises(Stop):
            extract(raw, True, 2, {})

    def test_credentials_are_rejected_before_rendering_or_requesting(self):
        for value in ({"password": "fake"}, {"api_key": "example"}, "Bearer confidential-test-string"):
            with self.subTest(value=value), self.assertRaises(Stop):
                public_text(value)

    def test_source_url_restrictions(self):
        for url in ("javascript:alert(1)", "file:///etc/passwd", "//example.org",
                    "https://example.org/?token=example", "https://name:pw@example.org/"):
            with self.subTest(url=url), self.assertRaises(Stop):
                valid_url(url)

    def test_strict_booleans_and_enumerations(self):
        schema = record(safe={"type": "boolean"}, status={"type": "string", "enum": ["hold", "ok"]})
        validate({"safe": False, "status": "hold"}, schema)
        for response in ({"safe": 1, "status": "ok"}, {"safe": "true", "status": "ok"},
                         {"safe": True, "status": "unlisted"}):
            with self.subTest(response=response), self.assertRaises(Stop):
                validate(response, schema)
