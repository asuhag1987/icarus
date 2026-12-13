"""Build checkpoints use temporary roots, never the active build's marker."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import check
from icarus.evidence import Stop


class Checkpoint(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "AGENTS.md").write_text("Build rule")
        private = self.root / "private"
        private.mkdir()
        self.mission = private / "mission.json"
        self.mission.write_text('{"decision_context":"private objective"}')
        self.notes = private / "ICARUS-CONTEXT.md"
        self.notes.write_text("private decisions")
        runner = patch("check.subprocess.run")
        self.run_command = runner.start()
        self.addCleanup(runner.stop)

    def stage(self, *args):
        with redirect_stdout(StringIO()) as out:
            check.main(args, root=self.root)
        return out.getvalue()

    def test_display_is_explicit_and_local(self):
        with patch.dict("os.environ", {}, clear=True):
            self.assertNotIn("private", self.stage("start"))
            self.assertIn("private objective", self.stage("review", "--show"))
            self.assertIn("private decisions", self.stage("review", "--show"))
        with patch.dict("os.environ", {"CI": "true"}):
            output = self.stage("review", "--show")
            self.assertIn("Build rule", output)
            self.assertNotIn("private", output)
        self.assertNotIn("private", (self.root / "runs/checks/mandate").read_text())

    def test_missing_or_outdated_checkpoint_stops_before_tests(self):
        with self.assertRaises(Stop):
            self.stage("finish")
        for path in [self.mission, self.notes, self.root / "AGENTS.md"]:
            self.stage("start")
            path.write_text("changed")
            for stage in ("review", "finish"):
                with self.assertRaisesRegex(Stop, "Mandate changed"):
                    self.stage(stage)
        self.run_command.assert_not_called()

    def test_clean_checkout_runs_tests_then_drill(self):
        self.mission.unlink()
        self.notes.unlink()
        self.stage("start")
        self.stage("finish")
        self.assertEqual([call.args[0][1:] for call in self.run_command.call_args_list],
                         [["-m", "unittest", "discover", "-s", "tests"], ["crew.py", "drill"]])
        for call in self.run_command.call_args_list:
            self.assertEqual(call.args[0][0], sys.executable)
            self.assertEqual(call.kwargs, {"cwd": self.root, "check": True})

    def test_decision_change_during_either_command_invalidates_build(self):
        for index in (1, 2):
            self.stage("start")
            self.run_command.reset_mock()
            def change(*args, **kwargs):
                if self.run_command.call_count == index:
                    self.notes.write_text(str(index))
            self.run_command.side_effect = change
            with self.assertRaisesRegex(Stop, "Mandate changed"):
                self.stage("finish")
            self.assertEqual(self.run_command.call_count, index)

    def test_test_failure_cancels_drill(self):
        self.stage("start")
        self.run_command.side_effect = subprocess.CalledProcessError(1, "unittest")
        with self.assertRaises(subprocess.CalledProcessError):
            self.stage("finish")
        self.run_command.assert_called_once()
