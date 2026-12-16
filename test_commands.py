"""Exercise CLI dispatch with isolated task and job directories."""
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import codeforge
import runner


class CommandTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        shutil.copytree(codeforge.ROOT / "templates", self.root / "templates")
        for module in (runner, codeforge):
            self.enterContext(patch.object(module, "ROOT", self.root))
        self.call("tasks create cf-006")

    def call(self, command, expected=0):
        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            result = codeforge.main(command.split())
        self.assertEqual(result, expected, err.getvalue())
        return out.getvalue()

    def test_catalog_and_build(self):
        self.assertEqual(self.call("tasks list").strip(), "cf-006")
        data = json.loads(self.call("tasks info cf-006"))
        self.assertEqual(data["metadata"]["id"], "cf-006")
        self.assertTrue(data["instruction"])
        self.call("tasks create cf-006", 2)
        with patch("codeforge.subprocess.run") as build:
            self.call("build all")
            self.assertEqual(build.call_args.args[0], [
                "docker", "build", "-t", "codeforge-cf-006", str(self.root / "tasks/cf-006/environment")])

    def test_agents(self):
        with patch("runner.evaluate", return_value=0) as trial, patch.dict(os.environ, OPENAI_API_KEY="fake"):
            self.call("oracle cf-006")
            self.assertEqual(trial.await_args.args[1:], ("oracle", None))
            self.call("run cf-006 --agent openai --model example --max-tokens 17")
            self.assertEqual(trial.await_args.args[1:], ("openai", "openai/example"))
            self.assertEqual(trial.await_args.kwargs["max_tokens"], 17)

    def test_failed_batch_report_and_cleanup(self):
        self.call("tasks create cf-007")
        with patch.dict("sys.modules", {"harbor.trial.trial": None}):
            output = self.call("benchmark --all", 2)
        batch = output.splitlines()[0].split()[1]
        self.assertEqual(json.loads(output.splitlines()[-1])["error"], 2)
        report = json.loads(self.call(f"report --benchmark {batch} --format json"))
        self.assertEqual(report["overall"]["runs"], 2)
        self.assertIn("cf-006", self.call("report --format csv"))
        self.call("clean --task cf-006")
        self.assertIn("cf-006", self.call("report"))
        self.call("clean --task cf-006 --yes")
        self.assertNotIn("cf-006", self.call("report"))
        self.assertIn("cf-007", self.call("report"))
