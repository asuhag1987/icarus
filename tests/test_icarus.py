"""No calls leave this process. All provider responses are fixtures."""
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from icarus.__main__ import main, parse
from icarus.evidence import Stop, calculations, digest, encode, load_case, read
from icarus.runner import run, put

URL = "https://example.org/public"
CASE = {"id": "west", "task": "Recommend an action.", "facts": "No capacity today."}
SOURCES = {"sources": [{"url": URL, "market": "A", "claim": "Volunteers requested.",
                         "published": "unknown"}], "gaps": "Costs unknown."}
ANSWER = {"decision": "Wait", "option_id": "", "basis": "No capacity",
          "source_ids": [], "alternative": "Get a quote", "next_test": "Verify timing",
          "creative": "", "cash": "0", "founder_time": "unknown", "uncertainty": "Timing",
          "reverse_if": "Access changes", "review": "Next Tuesday"}


def response(obj=ANSWER, links=None):
    output = []
    if links is not None:
        output.append({"type": "web_search_call", "status": "completed",
                       "action": {"type": "search", "sources": [{"url": u} for u in links]}})
    output.append({"type": "message", "content": [{"type": "output_text", "text": encode(obj)}]})
    return {"status": "completed", "output": output, "usage": {"total_tokens": 77}}


class Fake:
    def __init__(self, *items):
        self.items = list(items)
        self.responses = self
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        item = self.items.pop(0)
        if callable(item):
            item = item()
        if isinstance(item, Exception):
            raise item

        class Reply:
            def model_dump(self, **_):
                return item
        return Reply()


class Checks(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        self.file = self.folder / "case.json"
        put(self.file, CASE)
        env = patch.dict(os.environ, {"OPENAI_API_KEY": "dummy-for-mocks"})
        env.start()
        self.addCleanup(env.stop)

    def args(self, *args, discover=False):
        cmd = ["discover"] if discover else ["decide", str(self.file)]
        return parse(cmd + ["--out", str(self.folder), *args])

    def call(self, *responses, discover=False):
        f = Fake(*responses)
        a = self.args("--live", "--allow-calls", "2" if discover else "1", discover=discover)
        folder, meta = run(a, lambda key: f)
        return folder, meta, f

    def test_demo_never_calls_provider(self):
        with patch("icarus.runner.Live", side_effect=AssertionError("Unexpected call")):
            with redirect_stdout(StringIO()) as out:
                self.assertEqual(main(["demo", "--out", str(self.folder)]), 0)
            self.assertIn("Recorded example", out.getvalue())

    def test_one_case_no_leakage(self):
        put(self.file, {"common_brief": "Global", "cases": [CASE, dict(CASE, id="other", facts="hidden")],
                        "answer_key": "confidential"})
        folder, m = run(self.args("--case", "west", "--methods", "none"))
        contents = (folder / "request.json").read_text()
        self.assertIn("Global", contents)
        self.assertNotIn("hidden", contents)
        self.assertNotIn("confidential", contents)
        self.assertEqual((m["state"], m["methods"], m["calls"]), ("prepared", {}, []))
        with self.assertRaises(Stop):
            load_case(self.file)

    def test_methods_are_switchable(self):
        for method in ["creative", "investment"]:
            _, m = run(self.args("--methods", method))
            self.assertEqual(m["methods"], {method: "v1"})

    def test_discovery_and_replay(self):
        folder, m, client = self.call(response(SOURCES, [URL]),
                                     response(dict(ANSWER, source_ids=["S1"])), discover=True)
        self.assertEqual(m["state"], "draft", m)
        self.assertEqual(len(client.calls), 2)
        one, two = client.calls
        self.assertEqual(one["tools"], [{"type": "web_search"}])
        self.assertEqual((one["max_tool_calls"], one["max_output_tokens"]), (5, 3000))
        self.assertLessEqual(one["timeout"], 120)
        self.assertTrue(one["text"]["format"]["strict"])
        self.assertNotIn("tools", two)
        self.assertNotIn("previous_response_id", two)
        self.assertIn(URL, (folder / "decision.md").read_text())
        self.assertEqual(m["calls"][0]["usage"]["total_tokens"], 77)
        self.assertEqual(m["calls"][0]["search_calls"], 1)
        self.assertNotIn("decision", read(folder / "evidence.json"))
        _, meta = run(parse(["decide", str(folder / "evidence.json"), "--answer",
                             str(folder / "answer.json"), "--out", str(self.folder)]))
        self.assertEqual(meta["revision"], m["revision"])
        self.assertEqual(meta["state"], "draft")
        self.assertEqual(meta["calls"], [])

    def test_discovery_needs_opt_in(self):
        for a in [self.args(discover=True), self.args("--live", discover=True),
                  self.args("--live", "--allow-calls", "1", discover=True)]:
            with self.assertRaises(Stop):
                run(a)

    def test_no_credentials(self):
        with patch.dict(os.environ, {}, clear=True), redirect_stderr(StringIO()) as err:
            self.assertEqual(main(["discover", "--live", "--allow-calls", "2"]), 1)
            self.assertIn("OPENAI_API_KEY", err.getvalue())

    def test_fabricated_source_rejected(self):
        for links in ([], ["https://example.net/other"], None):
            folder, m, f = self.call(response(SOURCES, links), discover=True)
            self.assertEqual((m["state"], len(f.calls)), ("failed", 1))
            self.assertFalse((folder / "decision.md").exists())

    def test_unknown_id_and_inline_link_rejected(self):
        for patch_ in ({"source_ids": ["made-up"]}, {"basis": "See https://example.org/fake"}):
            self.assertEqual(self.call(response(dict(ANSWER, **patch_)))[1]["state"], "failed")

    def test_refusal_incomplete_and_malformed(self):
        refused = response()
        refused["output"][0]["content"] = [{"type": "refusal", "refusal": "no"}]
        for raw in [refused, dict(response(), status="incomplete"), response({}),
                    response(dict(ANSWER, basis="")), response(links=[URL]),
                    dict(response(), usage={"output_tokens": 9010})]:
            folder, m, _ = self.call(raw)
            self.assertEqual(m["state"], "failed")
            self.assertFalse((folder / "decision.md").exists())

    def test_ambiguous_provider_failure_no_retries(self):
        for exc in [TimeoutError("private-string"), ConnectionError("private-string")]:
            folder, m, f = self.call(exc)
            self.assertEqual((m["state"], len(f.calls)), ("failed", 1))
            self.assertEqual(m["calls"][0]["state"], "unconfirmed")
            self.assertNotIn("private-string", (folder / "run.json").read_text())
            self.assertIsNone(read(folder.parent / "latest.json")["draft"])

    def test_input_changed_during_inference(self):
        def edit():
            put(self.file, dict(CASE, facts="Cancelled"))
            return response()
        folder, m, _ = self.call(edit)
        self.assertEqual(m["state"], "superseded")
        self.assertFalse((folder / "decision.md").exists())
        self.assertIsNone(read(folder.parent / "latest.json")["draft"])

    def test_newer_job_wins_even_if_old_one_finishes_last(self):
        def correction():
            put(self.file, dict(CASE, id="update", replaces="west", facts="Revised"))
            self.winner, m, _ = self.call(response())
            self.assertEqual(m["state"], "draft")
            put(self.file, CASE)  # Original facts restored, new run still owns the slot.
            return response()
        folder, m, _ = self.call(correction)
        self.assertEqual(m["state"], "superseded")
        self.assertEqual(read(folder.parent / "latest.json")["run"], self.winner.name)

    def test_wrong_import_revision(self):
        a = self.folder / "a.json"
        put(a, {"revision": digest(dict(CASE, facts="older")), "answer": ANSWER})
        _, meta = run(self.args("--answer", str(a)))
        self.assertEqual(meta["state"], "failed")

    def test_reject_secret_and_unsafe_job(self):
        with self.assertRaises(Stop):
            run(self.args("--job", "../../outside"))
        put(self.file, dict(CASE, data={"password": "do-not-send"}))
        with self.assertRaises(Stop):
            run(self.args())

    def test_budget_math_scoped_to_supplied_options(self):
        a = {"id": "m", "payers": 5, "cash_usd": 4.1, "minutes": 25}
        b = dict(a, id="n", cash_usd=11)
        c = dict(a, id="p", minutes=45)
        case = dict(CASE, data={"released_cash_usd": 10, "founder_minutes": 30,
                    "contribution_per_payer_usd": 2.5, "options": [a, b, c]})
        rows = calculations(case)
        self.assertEqual(rows[0]["conditional_net_usd"], "8.4")
        self.assertEqual([r["fits_limits"] for r in rows], [True, False, False])
        put(self.file, case)
        for choice in ("n", "p", "unlisted"):
            _, m, _ = self.call(response(dict(ANSWER, option_id=choice)))
            self.assertEqual(m["state"], "failed")
        self.assertEqual(self.call(response(dict(ANSWER, option_id="m")))[1]["state"], "draft")

    def test_search_cap_and_unsupported_choice(self):
        raw = response(SOURCES, [URL])
        raw["output"] = [raw["output"][0]] * 6 + [raw["output"][-1]]
        self.assertEqual(self.call(raw, discover=True)[1]["state"], "failed")
        self.assertEqual(self.call(response(dict(ANSWER, option_id="invented")))[1]["state"], "failed")

    def test_non_success_status_is_sanitized(self):
        error = RuntimeError("private-string")
        error.status_code = 401
        _, m, _ = self.call(error)
        self.assertIn("401", m["error"])
        self.assertNotIn("private-string", encode(m))

    def test_launcher_does_not_reuse_account(self):
        import start
        with patch("builtins.input", side_effect=["3", "RUN"]), patch("sys.stdin.isatty", return_value=True), \
                patch("pathlib.Path.is_file", return_value=True), patch("pathlib.Path.exists", return_value=True), \
                patch("getpass.getpass", return_value="local-project"), patch("start.launch", return_value=0) as chosen, \
                redirect_stdout(StringIO()), patch.dict(os.environ, {"OPENAI_ORG_ID": "elsewhere"}):
            self.assertEqual(start.main(), 0)
            env = chosen.call_args.kwargs["env"]
            self.assertEqual(env["OPENAI_API_KEY"], "local-project")
            self.assertNotIn("OPENAI_ORG_ID", env)
            self.assertNotIn("local-project", chosen.call_args.args)

    def test_cancel_launcher_before_install_or_use(self):
        import start
        with patch("builtins.input", side_effect=["3", ""]), patch("sys.stdin.isatty", return_value=True), \
                patch("start.launch", side_effect=AssertionError("should not run")), redirect_stdout(StringIO()):
            self.assertEqual(start.main(), 0)

    def test_decision_context_is_isolated_from_web_research(self):
        path = self.folder / "profile.json"
        put(path, {"public_question": "Compare teaching methods.", "decision_context": "Local detail 713"})
        f = Fake(response(SOURCES, [URL]), response(dict(ANSWER, source_ids=["S1"])))
        args = self.args("--live", "--allow-calls", "2", "--profile", str(path), discover=True)
        _, meta = run(args, lambda key: f)
        self.assertEqual(meta["state"], "draft")
        self.assertIn("Compare teaching methods.", f.calls[0]["input"])
        self.assertNotIn("Local detail 713", encode(f.calls[0]))
        self.assertIn("Local detail 713", f.calls[1]["input"])
        self.assertNotIn("tools", f.calls[1])

    def test_profile_change_during_research_supersedes_result(self):
        path = self.folder / "profile.json"
        put(path, {"public_question": "First project"})
        def update():
            put(path, {"public_question": "Second project"})
            return response(dict(ANSWER, source_ids=["S1"]))
        args = self.args("--live", "--allow-calls", "2", "--profile", str(path), discover=True)
        folder, meta = run(args, lambda _: Fake(response(SOURCES, [URL]), update))
        self.assertEqual(meta["state"], "superseded")
        self.assertFalse((folder / "decision.md").exists())

    def test_malformed_profile_fails_before_network(self):
        path = self.folder / "profile.json"
        put(path, {"decision_context": "missing public question"})
        args = self.args("--live", "--allow-calls", "2", "--profile", str(path), discover=True)
        with self.assertRaises(Stop):
            run(args, lambda _: self.fail("No provider should be created"))
