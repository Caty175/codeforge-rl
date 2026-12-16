"""Run a single CodeForge task with Harbor's Docker trial lifecycle."""
import argparse
import grading
import asyncio
import difflib
import json
import os
from pathlib import Path
import shlex
import sys
from time import monotonic
from task_config import project_root, load_task
from uuid import uuid4

ROOT = project_root()
KEYS = {"openai": "OPENAI_API_KEY", "anthropic": "ANTHROPIC_API_KEY"}


async def resources(env):
    """Docker cgroup v2 counters. Missing telemetry must not affect grading."""
    try:
        result = await env.exec("cd /sys/fs/cgroup && grep '^usage_usec ' cpu.stat && cat memory.peak",
                                timeout_sec=5)
        fields = (result.stdout or "").split()
        return int(fields[1]) / 1e6, int(fields[2]) if len(fields) >= 3 else None
    except Exception:
        return None, None


async def inventory(env):
    script = """
import hashlib, json, pathlib
root = pathlib.Path('/app')
files = {}
for path in root.rglob('*.py'):
    if path.is_file() and not path.is_symlink():
        with path.open('rb') as stream:
            files[str(path.relative_to(root))] = hashlib.file_digest(stream, 'sha256').hexdigest()
print(json.dumps(files))
"""
    result = await env.exec("python -I -S -c " + shlex.quote(script), timeout_sec=30)
    if result.return_code:
        raise RuntimeError("Cannot inventory Python files")
    return json.loads(result.stdout)


async def snapshot(env, module):
    path = shlex.quote("/app/" + module)
    result = await env.exec(
        f"if [ ! -e {path} ]; then exit 44; fi; test -f {path} && head -c 262145 {path}",
        timeout_sec=10)
    if result.return_code == 44:
        return None
    data = result.stdout or ""
    if result.return_code or len(data.encode()) > 262144:
        raise RuntimeError("Cannot capture target module (limit 256 KiB)")
    return data


def patch(module, before, after):
    lines = difflib.unified_diff(
        (before or "").splitlines(True), (after or "").splitlines(True),
        "a/" + module if before is not None else "/dev/null",
        "b/" + module if after is not None else "/dev/null")
    return "".join(line if line.endswith("\n") else line + "\n\\ No newline at end of file\n"
                   for line in lines)


async def evaluate(task, agent, model, *, benchmark=None, **overrides):
    started = monotonic()
    meta = load_task(task)['metadata']
    budget = meta['budget'] | overrides

    name = f"{task.name}-{uuid4().hex[:12]}"
    directory = ROOT / "jobs" / name
    directory.mkdir(parents=True)
    print(directory, flush=True)
    module = meta["module"]
    trial = None
    summary = dict(task=task.name, agent=agent, model=model, module=module,
                   category=meta["category"], benchmark=benchmark,
                   status="error", reward=None, budget=budget if model else None)
    try:
        if task.name not in grading.SUPPORTED:
            raise ValueError("Register an external scorer before running this task")
        from harbor.trial.hooks import TrialEvent
        from harbor.trial.trial import Trial, TrialConfig

        spec = (dict(import_path="coding_agent:CodingAgent", model_name=model, kwargs=budget)
                if agent in KEYS else dict(name=agent))
        config = TrialConfig(task=dict(path=task), trials_dir=directory.parent,
                             trial_name=name, agent=spec, verifier=dict(disable=True), environment=dict(type="docker"))
        trial = await Trial.create(config)
        snapshots = {}

        async def observe(event):
            with (directory / "events.jsonl").open("a", encoding="utf8") as log:
                print(json.dumps(dict(time=event.timestamp.isoformat(), event=event.event.value)), file=log)
            if event.event == TrialEvent.AGENT_START:
                network = await trial.agent_environment.exec("ls /sys/class/net", timeout_sec=10)
                if network.return_code or (network.stdout or "").split() != ["lo"]:
                    raise RuntimeError("Expected an offline Docker container")
                snapshots["before"] = await snapshot(trial.agent_environment, module)
                snapshots["files"] = await inventory(trial.agent_environment)
                snapshots["cpu"], _ = await resources(trial.agent_environment)
                snapshots["start"] = monotonic()
            elif event.event == TrialEvent.AGENT_END:
                elapsed = monotonic() - snapshots["start"]
                cpu, peak = await resources(trial.agent_environment)
                summary.update(agent_sec=round(elapsed, 4), peak_bytes=peak)
                if cpu is not None and snapshots["cpu"] is not None:
                    used = cpu - snapshots["cpu"]
                    summary.update(cpu_sec=round(used, 6), cpu_pct=round(100 * used / elapsed, 2))
                after = await snapshot(trial.agent_environment, module)
                snapshots["submission"] = after
                before = snapshots["before"]
                summary["changed"] = before != after
                (directory / "changes.patch").write_text(
                    patch(module, before, after), encoding="utf8", newline="")
                old = snapshots["files"]
                new = await inventory(trial.agent_environment)
                summary["python_files"] = {
                    "added": sorted(new.keys() - old.keys()),
                    "deleted": sorted(old.keys() - new.keys()),
                    "modified": sorted(p for p in old.keys() & new.keys() if old[p] != new[p]),
                }

        for event in TrialEvent:
            trial.add_hook(event, observe)
        result = await trial.run()
        if result.agent_result:
            usage = result.agent_result
            summary.update(input_tokens=usage.n_input_tokens, output_tokens=usage.n_output_tokens,
                           cost_usd=usage.cost_usd)
        if result.exception_info:
            summary["error"] = result.exception_info.exception_type
            return 2
        verdict = await asyncio.to_thread(grading.grade, task, snapshots["submission"])
        reward = verdict["reward"]
        summary["scorer"] = "host"
        if reward not in (0, 1) or "changed" not in summary:
            raise RuntimeError("Missing binary reward or change record")
        summary.update(status="passed" if reward else "failed", reward=reward)
        return 0 if reward else 1
    except Exception as exc:
        summary["error"] = type(exc).__name__
        raise
    finally:
        if model and trial is not None:
            summary.update(getattr(trial.agent, "metrics", {}))
        summary["duration_sec"] = round(monotonic() - started, 3)
        report = json.dumps(summary, indent=2)
        pending = directory / "summary.tmp"
        pending.write_text(report, encoding="utf8")
        pending.replace(directory / "summary.json")
        print(report)


def agent_options(parser, *, required=True):
    parser.add_argument("--agent", required=required, default="oracle", choices=["oracle", "nop", *KEYS])
    parser.add_argument("--model", help="Provider model ID without a provider prefix")
    parser.add_argument("--max-tokens", type=int, help="Output tokens per response")
    parser.add_argument("--max-output-tokens", type=int, help="Output tokens across the run")


def execute(parser, args, tasks, benchmark=None):
    overrides = {k: v for k, v in vars(args).items() if k.startswith("max_") and v is not None}
    if overrides and (args.agent not in KEYS or min(overrides.values()) <= 0):
        parser.error("Token budgets require an AI agent and positive integers")
    model = None
    if args.agent in KEYS:
        if not args.model or "/" in args.model:
            parser.error("Supply --model with a bare model ID")
        if not os.getenv(KEYS[args.agent]):
            parser.error("Set " + KEYS[args.agent] + " on the host")
        model = args.agent + "/" + args.model
    elif args.model:
        parser.error("Only AI agents take --model")
    async def run_trials():
        status = 0
        for task in tasks:
            try:
                code = await evaluate(task, args.agent, model, benchmark=benchmark, **overrides)
            except ModuleNotFoundError as exc:
                print(f"Missing {exc.name}. Install the runner extra with uv sync --extra runner", file=sys.stderr)
                code = 2
            except Exception as exc:
                print(f"{task.name}: {type(exc).__name__}: {exc}", file=sys.stderr)
                code = 2
            status = max(status, code)
        return status

    return asyncio.run(run_trials())


def main(argv):
    parser = argparse.ArgumentParser(prog="codeforge run")
    parser.add_argument("task", choices=sorted(p.parent.name for p in (ROOT / "tasks").glob("*/task.toml")))
    agent_options(parser)
    args = parser.parse_args(argv)
    return execute(parser, args, [ROOT / "tasks" / args.task])
