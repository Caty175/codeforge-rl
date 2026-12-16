"""Host-side Harbor agent. Only shell commands enter the task container."""
import json
import os

from harbor.agents.nop import NopAgent
from runner import KEYS
from task_config import DEFAULTS

SHELL = {"type": "function", "function": {
    "name": "shell", "description": "Run one shell command in the task container.",
    "parameters": {"type": "object", "properties": {"command": {"type": "string"}},
                   "required": ["command"], "additionalProperties": False}}}


async def complete(**kwargs):
    from litellm import acompletion
    return await acompletion(**kwargs)


class CodingAgent(NopAgent):
    def __init__(self, *args, max_tokens=DEFAULTS["max_tokens"],
                 max_output_tokens=DEFAULTS["max_output_tokens"], **kwargs):
        super().__init__(*args, **kwargs)
        self.max_tokens = max_tokens
        self.metrics = {"api_calls": 0}
        self.max_output_tokens = max_output_tokens

    @staticmethod
    def name():
        return "codeforge"

    def version(self):
        return "1.0.0"

    async def run(self, instruction, environment, context):
        messages = [
            {"role": "system", "content": "Solve the task in /app using the shell tool. "
             "Commands run separately. Edit the source, test your work, then reply without "
             "tool calls to finish. You have at most 30 turns."},
            {"role": "user", "content": instruction},
        ]
        key = os.environ[KEYS[self.model_name.split("/", 1)[0]]]
        priced = True
        self.logs_dir.mkdir(parents=True, exist_ok=True)

        def record(**entry):
            with (self.logs_dir / "execution.jsonl").open("a", encoding="utf8") as log:
                print(json.dumps(entry).replace(key, "[REDACTED]"), file=log)

        for turn in range(1, 31):
            remaining = self.max_output_tokens - (context.n_output_tokens or 0)
            if remaining <= 0:
                record(turn=turn, event="budget_exhausted")
                raise RuntimeError("Agent exhausted output token budget")
            limit = min(self.max_tokens, remaining)
            record(turn=turn, event="request", max_tokens=limit)
            self.metrics["api_calls"] += 1
            response = await complete(model=self.model_name, messages=messages,
                                      tools=[SHELL], max_tokens=limit, api_key=key,
                                      num_retries=0)
            usage = response.usage
            cost = (getattr(response, "_hidden_params", None) or {}).get("response_cost")
            if cost is None:
                try:
                    from litellm import completion_cost
                    cost = completion_cost(completion_response=response, model=self.model_name)
                except Exception:
                    cost = None
            priced = priced and cost is not None
            context.cost_usd = (context.cost_usd or 0) + cost if priced else None
            context.n_input_tokens = (context.n_input_tokens or 0) + usage.prompt_tokens
            context.n_output_tokens = (context.n_output_tokens or 0) + usage.completion_tokens
            self.metrics.update(input_tokens=context.n_input_tokens, output_tokens=context.n_output_tokens,
                                cost_usd=context.cost_usd)
            choice = response.choices[0]
            message = choice.message
            record(turn=turn, event="response", text=message.content, cost_usd=cost,
                   input_tokens=usage.prompt_tokens, output_tokens=usage.completion_tokens)
            if choice.finish_reason == "length":
                raise RuntimeError("Model output truncated")
            if not message.tool_calls:
                if choice.finish_reason != "stop":
                    raise RuntimeError("Unexpected model termination")
                return
            messages.append(message.model_dump(exclude_none=True))
            for call in message.tool_calls:
                if call.function.name != "shell":
                    raise ValueError("Unexpected tool")
                command = json.loads(call.function.arguments)["command"]
                record(turn=turn, event="command", command=command)
                result = await environment.exec(command, cwd="/app", timeout_sec=60)
                output = dict(exit_code=result.return_code, stdout=(result.stdout or "")[:12000],
                              stderr=(result.stderr or "")[:12000])
                record(turn=turn, event="result", **output)
                messages.append(dict(role="tool", tool_call_id=call.id, content=json.dumps(output)))
        raise RuntimeError("Agent reached the 30-turn limit")
