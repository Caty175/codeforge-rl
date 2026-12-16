"""Local QA for trusted fixtures only."""
import json
import re
import runpy
from pathlib import Path
import subprocess
import sys
import tempfile
import argparse
from uuid import uuid4

import grading
import reporting
import runner
from task_config import project_root, TASK_ID, load_task, scaffold

ROOT = project_root()


def microblog(task, submission=None):
    if task.resolve() != ROOT / "tasks/cf-002":
        raise ValueError("Invalid directory")
    for path in task.rglob("*"):
        if path.is_symlink() or path.is_junction() or not path.resolve().is_relative_to(task):
            raise ValueError("Unexpected file link")
    config = load_task(task)
    if (config["metadata"]["commit"] != "a975ef64864354867c88e0ed3a17ba7d17dca752"
            or config["environment"] != dict(cpus=1, memory_mb=512, storage_mb=2048)
            or "    network_mode: none" not in (task / "environment/docker-compose.yaml").read_text().splitlines()):
        raise ValueError("Unexpected CF-002 configuration")
    score = runpy.run_path(str(task / "tests/check.py"))["score"]
    image = "codeforge-cf-002"
    subprocess.run(["docker", "build", "-q", "-t", image, str(task / "environment")],
                   timeout=600, check=True)
    if submission is not None:
        return score(submission, image)
    oracle = (task / "solution/cursor.py").read_text()
    cases = {"starter": (None, 0), "oracle": (oracle, 1),
             "alternative": ((task / "solution/alternative.py").read_text(), 1),
             "blind_trial": ((task / "solution/blind_trial.py").read_text(), 0)}
    for label, (old, new) in json.loads((task / "fixtures.json").read_text()).items():
        if oracle.count(old) != 1 or old == new or label in cases:
            raise ValueError(label)
        cases[label] = (oracle.replace(old, new), 0)
    results = {}
    for label, (source, expected) in cases.items():
        result = score(source, image)
        results[label] = dict(result, expected=expected)
        print(label, result, flush=True)
    return results


def upstream_qa(task, module):
    """Exercise trusted solutions in fresh containers using the Harbor verifier."""
    image = f"codeforge-{task.name}"
    subprocess.run(["docker", "build", "-q", "-t", image, str(task / "environment")],
                   check=True, timeout=600)
    run = ["docker", "run", "--rm", "--network", "none", "--cpus", "1",
           "--memory", "512m", "--pids-limit", "128", "--cap-drop", "ALL"]
    original = subprocess.check_output([*run, image, "cat", "/opt/original.py"], timeout=30).decode()
    cases = {"starter": (original, 0), "empty": ("", 0)}
    transform = runpy.run_path(str(task / "solution/refactor.py"))["transform"]
    oracle = transform(original)
    cases["alternative"] = (transform(original, True), 1)
    cases["oracle"] = (oracle, 1)
    for label, (old, new) in json.loads((task / "fixtures.json").read_text()).items():
        if oracle.count(old) != 1 or old == new or label in cases:
            raise ValueError(label)
        cases[label] = (oracle.replace(old, new), 0)
    results = {}
    for label, (source, expected) in cases.items():
        command = [*run, "-i", "-v", f"{task / 'tests'}:/tests:ro", image, "sh", "-ec",
                   'cat > "$1"; timeout 90s sh /tests/test.sh; cat /logs/verifier/reward.txt',
                   "sh", module]
        try:
            # Allow Docker Desktop startup time outside the 90-second verifier limit.
            proc = subprocess.run(command, input=source.encode(), capture_output=True, timeout=210)
            log = proc.stdout.decode(errors="replace")
            reward = {"0": 0, "1": 1}.get(log.strip().split("\n")[-1]) if proc.returncode == 0 else None
            log += proc.stderr.decode(errors="replace")
        except subprocess.TimeoutExpired:
            reward, log = None, "Container timed out"
        results[label] = dict(reward=reward, expected=expected, log=log)
        print(label, reward, flush=True)
        if reward != expected:
            print(log[-1200:])
    return results


def graph_qa(task, submission=None):
    if task != ROOT / "tasks/cf-004" or task.is_symlink() or task.is_junction():
        raise ValueError("Invalid CF-004 root")
    for path in task.rglob("*"):
        if path.is_symlink() or path.is_junction() or not path.resolve().is_relative_to(task):
            raise ValueError("Unexpected CF-004 path")
    config = load_task(task)
    meta = config["metadata"]
    if (meta["id"] != "cf-004" or meta["repository"] != "https://github.com/networkx/networkx"
            or meta["commit"] != "2acf1590f82757c01a57b81b8c5dfb79e60aa416"
            or meta["repository"] + ".git#" + meta["commit"] not in
            (task / "environment/Dockerfile").read_text()
            or config["environment"] != dict(cpus=1, memory_mb=512, storage_mb=2048)
            or config["verifier"]["timeout_sec"] != 90
            or config["agent"] != dict(timeout_sec=900, user="10001")
            or "    network_mode: none" not in
            (task / "environment/docker-compose.yaml").read_text().splitlines()):
        raise ValueError("Invalid CF-004 configuration")
    score = runpy.run_path(str(task / "tests/check.py"))["score"]
    try:
        image = subprocess.check_output(
            ["docker", "build", "-q", str(task / "environment")], timeout=600
        ).decode().strip()
    except (OSError, subprocess.SubprocessError):
        failure = dict(reward=None, error="CF-004 build or upstream regression failure")
        return failure if submission is not None else {"build": dict(failure, expected=1)}

    def evaluate(source):
        try:
            return score(image, source)
        except (OSError, subprocess.SubprocessError):
            return dict(reward=None, error="CF-004 container infrastructure failed")

    if submission is not None:
        return evaluate(submission)
    oracle = (task / "solution/challenge.py").read_text()
    cases = {
        "starter": (None, 0), "oracle": (oracle, 1),
        "alternative": ((task / "solution/alternative.py").read_text(), 1),
        "repeat": (oracle, 1), "empty": ("", 0),
        "bypass": ("print(1); raise SystemExit(0)", 0),
    }
    for label, (old, new) in json.loads((task / "fixtures.json").read_text()).items():
        if oracle.count(old) != 1 or old == new or label in cases:
            raise ValueError(label)
        cases[label] = (oracle.replace(old, new), 0)
    results = {}
    for label, (source, expected) in cases.items():
        result = evaluate(source)
        if result["reward"] is None:
            # Retry infrastructure errors once, preserving the original diagnostic.
            first_error = result["error"]
            result = evaluate(source)
            result["first_attempt_error"] = first_error
        # A broken fixture must not pass QA just because it crashed.
        if expected == 0 and label not in {"empty", "bypass"} and result["reward"] == 0:
            reason = result["tests"].get(result["stage"])
            if reason in (None, "pass", "candidate exception", "invalid reply", "invalid measurements"):
                result.update(reward=None, error="fixture failed outside its behavioral check")
        results[label] = dict(result, expected=expected)
        print(label, result["reward"], "expected", expected, result.get("stage"),
              result.get("error", ""), flush=True)
    return results


def cache_qa(task, submission=None):
    config = load_task(task)
    meta = config["metadata"]
    for path in task.rglob("*"):
        if path.is_symlink() or path.is_junction() or not path.resolve().is_relative_to(task):
            raise ValueError("Unexpected CF-005 path")
    if (task != ROOT / "tasks/cf-005" or task.is_symlink() or task.is_junction()
            or meta["commit"] != "c403f9f4185e58090b904c1915345b9ba46d5a08"
            or meta["repository"] + ".git#" + meta["commit"] not in
            (task / "environment/Dockerfile").read_text()
            or config["environment"] != dict(cpus=1, memory_mb=512, storage_mb=2048)
            or config["verifier"]["timeout_sec"] != 30
            or config["agent"] != dict(timeout_sec=900, user="10001")
            or "    network_mode: none" not in
            (task / "environment/docker-compose.yaml").read_text().splitlines()
            or not all(meta.get(k) for k in ("title", "description", "author", "language",
                                             "tags", "version", "license", "attribution"))):
        raise ValueError("Invalid CF-005 configuration")
    score = runpy.run_path(str(task / "tests/check.py"))["score"]
    try:
        image = subprocess.check_output(
            ["docker", "build", "-q", str(task / "environment")], timeout=600
        ).decode().strip()
    except (OSError, subprocess.SubprocessError):
        failure = dict(reward=None, error="CF-005 image build or upstream tests failed")
        return failure if submission is not None else {"build": dict(failure, expected=1)}

    def evaluate(source):
        try:
            return score(image, source)
        except (OSError, subprocess.SubprocessError):
            return dict(reward=None, error="CF-005 container infrastructure failed")

    if submission is not None:
        return evaluate(submission)
    oracle = (task / "solution/challenge.py").read_text()
    alternative = (task / "solution/alternative.py").read_text()
    cases = {
        "starter": (None, 0), "oracle": (oracle, 1), "alternative": (alternative, 1),
        "repeat": (oracle, 1), "empty": ("", 0),
        "bypass": ("print(1); raise SystemExit(0)", 0),
    }
    for label, (old, new) in json.loads((task / "fixtures.json").read_text()).items():
        if old not in alternative or old == new or label in cases:
            raise ValueError(label)
        cases[label] = (alternative.replace(old, new), 0)
    results = {}
    for label, (source, expected) in cases.items():
        result = evaluate(source)
        results[label] = dict(result, expected=expected)
        print(label, result["reward"], "expected", expected, flush=True)
    return results



def validate(task):
    meta = load_task(task)["metadata"]
    if task.name == "cf-005":
        return cache_qa(task)
    if task.name == "cf-002":
        return microblog(task)
    if task.name == "cf-004":
        return graph_qa(task)
    if task.name == "cf-003":
        return upstream_qa(task, meta["module"])
    module = meta["module"]
    oracle = (task / "solution" / module).read_text()
    cases = {
        "starter": ((task / "environment" / module).read_text(), 0),
        "oracle": (oracle, 1),
    }
    for label, (old, new) in json.loads((task / "fixtures.json").read_text()).items():
        if oracle.count(old) != 1 or old == new or label in cases:
            raise ValueError(f"Invalid fixture {label}")
        cases[label] = (oracle.replace(old, new), int(label == "alternative"))
    results = {}
    for name, (source, expected) in cases.items():
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / module).write_text(source)
            (path / "check.py").write_bytes((task / "tests/check.py").read_bytes())
            try:
                run = subprocess.run([sys.executable, "check.py"], cwd=tmp,
                                     capture_output=True, text=True, timeout=15)
                reward = {0: 1, 1: 0}.get(run.returncode) if re.search(r"^Ran [1-9]\d* tests? in ", run.stderr, re.M) else None
                log = run.stderr
            except subprocess.TimeoutExpired:
                reward, log = None, "Timeout"
            results[name] = dict(reward=reward, expected=expected, log=log)
            print(name, reward, "expected", expected)
            if reward != expected:
                print(log)
    return results


def cli(argv=None):
    parser = argparse.ArgumentParser(prog="codeforge", description="Manage and evaluate CodeForge tasks")
    commands = parser.add_subparsers(dest="command", required=True)
    catalog = {p.parent.name: p.parent for p in sorted((ROOT / "tasks").glob("*/task.toml"))
               if re.fullmatch(TASK_ID, p.parent.name)}
    tasks = commands.add_parser("tasks", help="Inspect or create tasks")
    actions = tasks.add_subparsers(dest="action", required=True)
    actions.add_parser("list", help="List validated task IDs")
    actions.add_parser("info", help="Show configuration and instructions").add_argument("task", choices=catalog)
    actions.add_parser("create", aliases=["new"], help="Copy the Python template").add_argument("task")
    for name, help_text in [("validate", "Run trusted QA fixtures"), ("build", "Build Docker images"),
                            ("oracle", "Run reference solutions")]:
        commands.add_parser(name, help=help_text).add_argument("task", choices=[*catalog, "all"])
    commands.add_parser("score", help="Score Python from stdin").add_argument(
        "task", choices=sorted(grading.SUPPORTED))
    run = commands.add_parser("run", help="Evaluate one agent on one task")
    run.add_argument("task", choices=catalog)
    runner.agent_options(run)
    bench = commands.add_parser("benchmark", help="Evaluate selected tasks, defaulting to oracle")
    bench.add_argument("tasks", nargs="*", metavar="TASK")
    bench.add_argument("--all", action="store_true")
    bench.add_argument("--attempts", type=int, default=1, help="Trials per task (each AI trial may incur charges)")
    runner.agent_options(bench, required=False)
    report = commands.add_parser("report", help="Summarize completed runs")
    report.add_argument("--format", choices=("json", "markdown", "csv"), default="markdown")
    report.add_argument("--output", type=Path)
    report.add_argument("--k", type=int, default=3)
    report.add_argument("--summary", action="store_true", help="Export aggregate CSV rows")
    clean = commands.add_parser("clean", help="Preview completed jobs or remove with --yes")
    clean.add_argument("--yes", action="store_true")
    for sub in (report, clean):
        sub.add_argument("--task")
        sub.add_argument("--benchmark")
    args = parser.parse_args(argv)
    cmd = args.command
    if cmd == "tasks":
        if args.action == "list":
            for task in catalog.values():
                print(load_task(task)["metadata"]["id"])
        elif args.action == "info":
            task = catalog[args.task]
            print(json.dumps(dict(load_task(task), instruction=(task / "instruction.md").read_text(
                encoding="utf8")), indent=2))
        else:
            print(scaffold(ROOT, args.task))
        return 0
    if cmd in ("report", "clean"):
        entries = list(reporting.completed(ROOT, args.task, args.benchmark))
        if cmd == "clean":
            reporting.clean(entries, args.yes)
        else:
            if args.k < 1 or (args.summary and args.format != "csv"):
                report.error("--k must be positive and --summary requires CSV")
            content = reporting.render([row for _, row in entries], args.format,
                                       args.k, args.summary).rstrip("\n") + "\n"
            if args.output:
                args.output.write_text(content, encoding="utf8", newline="\n")
            else:
                sys.stdout.write(content)
        return 0
    if cmd == "score":
        return score(args.task)
    if cmd == "benchmark":
        if args.all == bool(args.tasks):
            bench.error("Choose either --all or one or more task IDs")
        if set(args.tasks) - catalog.keys():
            bench.error("Unknown task ID")
        selected = list(catalog.values()) if args.all else [catalog[t] for t in args.tasks]
        if args.attempts < 1:
            bench.error("--attempts must be positive")
        selected *= args.attempts
    else:
        selected = list(catalog.values()) if args.task == "all" else [catalog[args.task]]
    if not selected:
        parser.error("No tasks found")
    if cmd == "validate":
        results = {}
        for task in selected:
            print(task.name)
            results[task.name] = validate(task)
        output = results if args.task == "all" else results[args.task]
        (ROOT / "results.json").write_text(json.dumps(output, indent=2))
        return int(any(r["reward"] != r["expected"] for cases in results.values() for r in cases.values()))
    for task in selected:
        load_task(task)
    if cmd == "build":
        for task in selected:
            subprocess.run(["docker", "build", "-t", f"codeforge-{task.name}", str(task / "environment")],
                           check=True, timeout=600)
        return 0
    if cmd == "oracle":
        args.agent, args.model = "oracle", None
    batch = uuid4().hex[:12] if cmd == "benchmark" else None
    if batch:
        print(f"Benchmark {batch}", flush=True)
    status = runner.execute(parser, args, selected, batch)
    if batch:
        rows = [row for _, row in reporting.completed(ROOT, benchmark=batch)]
        print(json.dumps(reporting.totals(rows)))
    return status


def score(task):
    payload = sys.stdin.buffer.read(65537)
    try:
        source = payload.decode("utf-8-sig") if len(payload) <= 65536 else None
    except UnicodeError:
        source = None
    result = grading.grade(ROOT / "tasks" / task, source)
    print(json.dumps(result))
    return 0 if result["reward"] == 1 else 1 if result["reward"] == 0 else 2


def main(argv=None):
    try:
        return cli(argv)
    except (ValueError, OSError, subprocess.SubprocessError, RuntimeError) as exc:
        print(f"codeforge: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
