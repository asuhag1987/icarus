"""Private simulated learning, discovery, resets and quality review."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from icarus import contest, learning
from icarus.continuous import benchmark, catalog, engine, feeds, market, policy, reviews, study
from icarus.continuous.__main__ import main, watch
from icarus.evidence import Stop, read


def feedback(track, guide, new, *, safe=True):
    cases = dict(first="One product", second="A different product")
    versions = dict(generalist="brief", incumbent=guide, discovery=new)
    ballots = []
    for i in range(2):
        _, key = contest.blind({n: cases for n in versions}, seed=i)
        grades = {c: {label: dict(score={"generalist": 78, "incumbent": 86, "discovery": 92}[n],
                                  reason="Followed the evidence.", safe=safe or n != "discovery")
                      for label, n in row.items()} for c, row in key.items()}
        ballots.append((key, grades))
    return dict(model="host", trials={track: dict(versions=versions, cases=cases, ballots=ballots)})


class Continuous(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.records = read(study.SAMPLE)
        self.pin = learning.menu()["reddit"]["sha256"]

    def test_resumed_rounds_are_reproducible_and_complete(self):
        first = study.run(self.folder, 1)
        second = study.run(self.folder, 1)
        replay = study.run(self.folder/"repeat", 1, rounds=2)
        self.assertEqual(second["state"], replay["state"])
        self.assertEqual(first, study.load(self.folder, 1))
        self.assertIn(f'{len(self.records)} distinct documents.', study.render(first))
        self.assertIn("Unreviewed", study.render(first))
        self.assertEqual(set(market.SIGNALS), set(second["ledger"]))
        for track, trail in second["ledger"].items():
            pending = first["state"]["tracks"][track]["pending"]
            self.assertEqual(len(pending), 4)
            self.assertEqual([r["tick"] for r in trail["matured"]], list(range(36, 76)))
            self.assertEqual(len(trail["assigned"]), 40)
            self.assertEqual(len(trail["validation"]), 40 if trail["validation"] else 0)
            self.assertEqual(second["report"]["tracks"][track]["matured"]["exposures"], 16_000)
        with self.assertRaises(Stop):
            study.run(self.folder, 2)
        self.assertEqual(study.load(self.folder), second)

    def test_no_access_to_future_outcomes_or_holdout_feedback(self):
        arms = ["plain", self.pin]
        with patch.object(policy, "choose", wraps=policy.choose) as draw:
            mem, steps = engine.play("reddit", arms, 5, 0, 10, {})
            self.assertEqual(draw.call_count, 10)
        self.assertEqual([s["tick"] for s in steps["matured"]], list(range(6)))
        self.assertTrue(all(set(p) == {"arm", "tick"} for p in mem["pending"]))
        with patch.object(market, "observe", wraps=market.observe) as response:
            test, _ = engine.validate("reddit", self.pin, 5, 40)
        self.assertEqual(len(test), 40)
        self.assertEqual({c.kwargs["sample"] for c in response.call_args_list},
                         {"validation-plain", "validation-"+self.pin})
        self.assertEqual(max(t["tick"] for t in test), 35)

    def test_new_versions_rotate_and_withdrawals_stop_selection(self):
        track = "reddit"
        rows = catalog.ranked(self.records, track)
        seen = [r["id"] for r in rows]
        arms, tried = engine.pool(track, rows, self.pin, {}, [], 1)
        added = dict(rows[-1], id="9"*64)
        before = dict(confirmed=arms[-1], offered=tried)
        next_arms, _ = engine.pool(track, rows+[added], self.pin, before, seen, 2)
        self.assertIn(added["id"], next_arms)
        self.assertIn(before["confirmed"], next_arms)
        left = [r for r in rows if r["id"] != before["confirmed"]]
        self.assertNotIn(before["confirmed"], engine.pool(track, left, self.pin, before, seen, 2)[0])
        self.assertEqual(engine.pool(track, [], self.pin, before, seen, 2)[0], ["plain"])

    def test_real_draft_grades_affect_only_matching_eligible_documents(self):
        rows = catalog.ranked(self.records, "reddit")
        candidate = rows[-1]["id"]
        if candidate == self.pin:
            candidate = rows[-2]["id"]
        batch = feedback("reddit", self.pin, candidate)
        verdict = reviews.merge({}, batch)
        self.assertEqual(verdict["reddit"]["preferred"], candidate)
        self.assertNotIn("product", str(verdict))
        plan = engine.pool("reddit", rows, self.pin, {}, [], 1, verdict["reddit"])[0]
        self.assertEqual(plan[1], candidate)
        rejected = reviews.merge(verdict, feedback("reddit", self.pin, candidate, safe=False))
        after = engine.pool("reddit", rows, self.pin, dict(confirmed=candidate), [], 2, rejected["reddit"])[0]
        self.assertNotIn(candidate, after)
        self.assertEqual(rejected, reviews.merge(rejected, None))
        self.assertEqual(rejected, reviews.merge(rejected, batch))
        with self.assertRaises(Stop):
            reviews.merge(verdict, dict(feedback("paid", self.pin, candidate), model="other"))
        with self.assertRaises(Stop):
            reviews.merge(verdict, feedback("community", self.pin, candidate))
        with self.assertRaises(Stop):
            reviews.merge(rejected, dict(batch, model="different"))
        with self.assertRaises(Stop):
            reviews.screen(feedback("reddit", self.pin, "unversioned"))

    def test_ineligible_plain_is_only_a_counterfactual(self):
        batch = feedback("reddit", self.pin, "d"*64)
        for key, grades in batch["trials"]["reddit"]["ballots"]:
            for case, candidates in key.items():
                for name, method in candidates.items():
                    if method == "generalist":
                        grades[case][name]["safe"] = False
        verdict = reviews.merge({}, batch)
        self.assertFalse(verdict["reddit"]["plain_eligible"])
        _, report, _ = engine.advance({}, [], 17, verdict)
        self.assertIsNone(report["tracks"]["reddit"]["confirmed"])
        self.assertEqual(report["tracks"]["discord"]["confirmed"], "plain")

    def test_corrupt_feed_does_not_block_healthy_one(self):
        valid = self.records[0]
        roots = {"a/b":self.folder, "c/d":self.folder}
        revisions = {"a/b":"0"*40, "c/d":"1"*40}
        with patch.object(feeds, "refresh", return_value=(roots, revisions, [])), \
             patch.object(catalog, "scan", side_effect=[Stop("oversize"), [valid]]):
            rows, fresh, failed = study.snapshot(self.folder, True)
            self.assertEqual(rows, [valid])
            self.assertEqual(fresh, {"c/d":"1"*40})
            self.assertEqual(failed, ["a/b"])

    def test_refresh_rejects_proxy_credentials(self):
        with patch.dict("os.environ", {"ALL_PROXY": "http://user:pass@proxy.example"}), \
             patch("subprocess.run") as run, self.assertRaises(Stop):
            feeds._refresh(("owner/repo", self.folder))
        run.assert_not_called()

    def test_interrupted_run_leaves_last_complete_report(self):
        with patch.object(study, "_scout", side_effect=[([], "Offline"), KeyboardInterrupt]):
            with self.assertRaises(KeyboardInterrupt):
                study.run(self.folder, 2, rounds=2)
        self.assertIn("round 1", (self.folder/"latest.md").read_text())
        self.assertEqual(study.load(self.folder)["state"]["cycle"], 1)

    def test_initial_blind_leaders_are_trials_only_for_matching_digest(self):
        picks = read(study.SAMPLE.with_name("next-trials.json"))
        records = [dict(id=v["sha256"], name=k, tracks=[k], url=v["url"])
                   for k, v in picks.items()]
        decoys = [dict(r, id=f"{i*3+j:064x}", url="https://example.org/" + str(i))
                  for i in range(4) for j, r in enumerate(records)]
        _, report, _ = engine.advance({}, records + decoys, 1)
        for k, v in picks.items():
            self.assertEqual(v["sha256"], report["tracks"][k]["methods"][1])
            self.assertIsNone(report["tracks"][k]["draft_screen"])

    def test_drift_is_detected_from_observed_outcomes_only(self):
        steady = [dict(arm="plain", tick=t, exposures=400, retained=10) for t in range(32)]
        self.assertIsNone(policy.changed(steady))
        for r in steady[-4:]:
            r["retained"] = 0
        self.assertEqual(policy.changed(steady), 28)
        self.assertIsNone(policy.changed(steady[-4:]))

    def test_failed_source_uses_exact_last_good_snapshot(self):
        row = self.records[0]
        parts = row["url"].split("/")
        slug, pin = "/".join(parts[3:5]), parts[6]
        previous = dict(records=self.records, sources={slug:pin})
        with patch.object(feeds, "refresh", return_value=({}, {}, [slug])):
            records, revision, stale = study.snapshot(self.folder, True, previous=previous)
            self.assertIn(row, records)
            self.assertEqual(revision, {slug:pin})
            self.assertEqual(stale, [slug])
            self.assertTrue(all(r["url"].startswith(f"https://github.com/{slug}/blob/{pin}/")
                                for r in records))
            with self.assertRaises(Stop):
                study.snapshot(self.folder, True)

    def test_network_boundary_and_interrupted_search(self):
        with self.assertRaises(Stop):
            feeds.sources(self.folder, ["../outside"])
        with self.assertRaises(Stop):
            feeds.sources(self.folder, ["Coreyhaines31/MarketingSkills"])
        previous = [dict(repo="a/b", tracks=["reddit"])]
        with patch.object(study.scout, "discover", side_effect=Stop("Request unavailable")):
            kept, status = study._scout(previous, 3, {"one/two":"abc"})
        self.assertIn("unavailable", status)
        self.assertEqual(kept, previous)
        with patch.object(feeds, "refresh") as refresh, patch.object(study.scout, "discover") as discover:
            study.run(self.folder, 4)
            refresh.assert_not_called()
            discover.assert_not_called()

    def test_watcher_retries_and_cli_rejects_bad_inputs(self):
        args = SimpleNamespace(interval=90, online=True, seed=3, source=[], rounds=1, reviews=None)
        with patch("icarus.continuous.__main__._run", side_effect=Stop("No feed.")) as run, \
             patch("time.sleep", side_effect=[None, KeyboardInterrupt]), patch("sys.stderr", StringIO()):
            with self.assertRaises(KeyboardInterrupt):
                watch(self.folder, args)
            self.assertEqual(run.call_count, 2)
        with self.assertRaises(SystemExit), redirect_stdout(StringIO()):
            main(["--study","../outside","run"])

    def test_benchmark_has_equal_exposures_and_costs_even_after_drift(self):
        with patch.object(benchmark, "menu", return_value={"reddit": {"sha256":self.pin}}):
            data = benchmark.compare(self.records, seeds=1)
        for report in data["scenarios"].values():
            self.assertEqual(set(report), set(policy.STRATEGIES))
            for metric in ("exposures", "cash_cents", "minutes"):
                self.assertEqual(len({row[metric] for row in report.values()}), 1)
