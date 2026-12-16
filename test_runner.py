"""Offline provider tests using real Harbor/Docker and scripted model replies."""
import json
import os
import shlex
import unittest
from unittest.mock import patch

from runner import ROOT, KEYS, main
from litellm import ModelResponse


class RunnerTests(unittest.TestCase):
    def test_providers(self):
        source = (ROOT / "tasks/cf-001/solution/gateway.py").read_text()
        for provider, key in KEYS.items():
            with self.subTest(provider=provider), patch.dict(os.environ, {key: "fake-test-key"}):
                command = "printf %s " + shlex.quote(source) + " > gateway.py"
                replies = [
                    dict(tool_calls=[dict(id="cmd1", type="function", function=dict(
                        name="shell", arguments=json.dumps(dict(command=command))))]),
                    dict(content="Done"),
                ]

                async def scripted(**kwargs):
                    self.assertEqual(kwargs["model"], provider + "/test-model")
                    self.assertEqual(kwargs["api_key"], "fake-test-key")
                    message = replies.pop(0)
                    if not replies:
                        self.assertEqual(kwargs["messages"][-1]["role"], "tool")
                    response = ModelResponse(choices=[dict(
                        message=dict(role="assistant", **message),
                        finish_reason="tool_calls" if replies else "stop")],
                        usage=dict(prompt_tokens=10, completion_tokens=2))
                    response._hidden_params["response_cost"] = 0.001
                    return response

                with patch("coding_agent.complete", side_effect=scripted):
                    self.assertEqual(main(["cf-001", "--agent", provider, "--model", "test-model"]), 0)
                self.assertFalse(replies)


if __name__ == "__main__":
    unittest.main()
