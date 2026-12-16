import asyncio
import os
from pathlib import Path
import shutil
import sys
import tempfile
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch

from codeforge import ROOT, validate
from task_config import load_task, scaffold


class ConfigTests(unittest.TestCase):
    def test_template(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(ROOT / "templates", root / "templates")
            task = scaffold(root, "cf-999")
            cases = validate(task)
            self.assertTrue(all(v["reward"] == v["expected"] for v in cases.values()))
            with self.assertRaises(FileExistsError):
                scaffold(root, "cf-999")
            with self.assertRaises(ValueError):
                scaffold(root, "../cf-999")
            path = task / "task.toml"
            original = path.read_text()
            for old, new in [("4096", "true"), ("122880", "0"), ("900.0", "nan"),
                             ("challenge.py", "../foo.py"), ("cf-999", "cf-998"),
                             ("max_tokens", "max_token"), ("cpus = 1", "cpus = -1")]:
                with self.subTest(new=new), self.assertRaises(ValueError):
                    path.write_text(original.replace(old, new))
                    load_task(task)

    def test_catalog(self):
        for path in (ROOT / "tasks").glob("*/task.toml"):
            load_task(path.parent)

    def test_budget(self):
        with patch.dict(sys.modules, {"harbor.agents.nop": NS(NopAgent=object)}):
            sys.modules.pop("coding_agent", None)
            import coding_agent
        agent = coding_agent.CodingAgent(max_tokens=4, max_output_tokens=6)
        agent.model_name = "openai/test"
        context = NS(n_input_tokens=0, n_output_tokens=5)
        response = NS(usage=NS(prompt_tokens=10, completion_tokens=1),
                      choices=[NS(finish_reason="stop", message=NS(content="done", tool_calls=[]))])
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, OPENAI_API_KEY="test"), patch.object(
                coding_agent, "complete", return_value=response) as complete:
            agent.logs_dir = Path(tmp)
            asyncio.run(agent.run("test", None, context))
            self.assertEqual(complete.call_args.kwargs["max_tokens"], 1)
            with self.assertRaisesRegex(RuntimeError, "exhausted"):
                asyncio.run(agent.run("test", None, context))
            complete.assert_awaited_once()
