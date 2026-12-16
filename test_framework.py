"""Offline orchestration tests. Docker acceptance cases live in check_submissions."""
import asyncio
from contextlib import redirect_stdout
from datetime import datetime
from enum import Enum
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace as NS
import unittest
from unittest.mock import AsyncMock, patch

import codeforge
import grading
import runner

TASKS = codeforge.ROOT / "tasks"


class Framework(unittest.TestCase):
    def setUp(self):
        self.enterContext(redirect_stdout(io.StringIO()))

    def test_fixture_dispatch(self):
        for name in ("cf-002", "cf-004", "cf-005"):
            task = TASKS / name
            valid = {p.read_text() for p in (task/"solution").glob("*.py") if p.name != "blind_trial.py"}

            def score(*args):
                return dict(reward=int(any(a in valid for a in args)), stage="check", tests={"check":"mismatch"})

            with patch("runpy.run_path", return_value={"score":score}), patch("subprocess.run"), patch(
                    "subprocess.check_output", return_value=b"sha256:" + b"0"*64):
                results = codeforge.validate(task)
                self.assertEqual(results["oracle"]["expected"], 1)
                self.assertTrue(all(r["reward"] == r["expected"] for r in results.values()), name)
                self.assertEqual(grading.grade(task, "invalid")["reward"], 0)

    def test_dotenv_fixture_generation(self):
        task = TASKS/"cf-003"
        pairs = json.loads((task/"fixtures.json").read_text())
        oracle = "\n".join(dict.fromkeys(old for old, new in pairs.values()))
        def transform(_, alternate=False):
            return "alternative" if alternate else oracle

        def run(*args, **kwargs):
            accepted = kwargs.get("input") in (oracle.encode(), b"alternative")
            return NS(stdout=b"1" if accepted else b"0", stderr=b"", returncode=0)

        with patch("runpy.run_path", return_value={"transform":transform}), patch(
                "subprocess.check_output", return_value=b"starter"), patch("subprocess.run",side_effect=run):
            results = codeforge.validate(task)
            self.assertTrue(all(r["reward"] == r["expected"] for r in results.values()))

    def test_observation_boundary(self):
        task = TASKS/"cf-001"
        for stdout in (b"1", b'{"reward":1}', b"invalid"):
            with patch("subprocess.run", return_value=NS(stdout=stdout,returncode=0)) as call:
                self.assertEqual(grading.grade(task,"pass","image")["reward"], 0)
                cmd = call.call_args.args[0]
                self.assertIn("--read-only", cmd)
                self.assertNotIn("-v",cmd)
                self.assertNotIn("--mount",cmd)
                self.assertEqual(cmd[cmd.index("--network")+1],"none")
        with patch("subprocess.run",side_effect=[subprocess.TimeoutExpired("docker",35),None]) as call:
            self.assertIsNone(grading.observe(task,"image","pass",[]))
            self.assertEqual(call.call_args.args[0][:3],["docker","rm","-f"])
        with patch("subprocess.run",return_value=NS(returncode=125)):
            with self.assertRaises(RuntimeError):
                grading.observe(task,"image","pass",[])

    def test_structural_checks(self):
        task = TASKS/"cf-003"
        for value in ("", "pass", "def broken(", "x"*65537):
            self.assertEqual(grading.grade(task,value)["reward"],0)
        src = "".join(f"def {name}(): pass\n" for name in
                      ("set_key","unset_key","load_dotenv","dotenv_values"))
        self.assertFalse(grading.shared_boundaries(src))
        src += "def shared(): rewrite(); parse_stream(); with_warn_for_invalid_lines(); find_dotenv(); DotEnv()"
        with patch("grading.observe",side_effect=[["original"],["different"]]):
            self.assertEqual(grading.grade(task,src,"image")["reward"],0)

    def test_score_limits(self):
        for raw in (b"",b"x"*65537,b"\xff"):
            with patch("sys.stdin", NS(buffer=io.BytesIO(raw))):
                self.assertEqual(codeforge.main(["score","cf-001"]),1)

    def test_host_decides_reward(self):
        class Event(Enum):
            AGENT_START = "start"
            AGENT_END = "end"

        hooks = {}
        outputs = ["lo", "old", '{"gateway.py":"old"}', "usage_usec 1 2",
                   "usage_usec 2 3", "new", '{"gateway.py":"new"}']
        env = NS(exec=AsyncMock(side_effect=[NS(stdout=o,return_code=0) for o in outputs]))

        async def run():
            for event in Event:
                await hooks[event](NS(event=event,timestamp=datetime.now()))
            return NS(exception_info=None,verifier_result=NS(rewards={"reward":1}),
                      agent_result=NS(n_input_tokens=5,n_output_tokens=3,cost_usd=None))

        trial = NS(agent_environment=env,run=run,add_hook=hooks.__setitem__)
        factory = NS(create=AsyncMock(return_value=trial))
        modules = {"harbor.trial.hooks":NS(TrialEvent=Event),
                   "harbor.trial.trial":NS(Trial=factory,TrialConfig=dict)}
        with tempfile.TemporaryDirectory() as tmp, patch.object(runner,"ROOT",Path(tmp)), patch.dict(
                sys.modules,modules), patch("grading.grade",return_value={"reward":0}) as score:
            self.assertEqual(asyncio.run(runner.evaluate(TASKS/"cf-001","oracle",None)),1)
            score.assert_called_once_with(TASKS/"cf-001","new")
            self.assertTrue(factory.create.await_args.args[0]["verifier"]["disable"])
            summary = json.loads(next(Path(tmp).rglob("summary.json")).read_text())
            self.assertEqual(summary["reward"],0)
            self.assertTrue(summary["changed"])
