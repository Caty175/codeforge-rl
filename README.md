# CodeForge RL

[Demo video](https://github.com/Caty175/codeforge-rl/releases/download/v0.1.0/codeforge-demo.mp4) · [Evaluation reports](reports/) · [Security findings](reports/security.md)

**Security update.** Use v0.1.1 or later and rebuild with `codeforge build all`. The original v0.1.0 preview predates the [image fixes](reports/security.md).

[Installation](docs/installation.md) · [Architecture](docs/architecture.md) · [Task authoring](docs/task_authoring.md) · [Verification](docs/verification.md) · [Security](docs/security.md) · [Evaluation](docs/evaluation.md)

Five Python challenges for evaluating coding agents. Each directory includes a task contract, starter image, reference implementation, verifier and local QA fixtures.

| Task | Exercise | What the verifier checks |
| --- | --- | --- |
| [CF-001](tasks/cf-001/instruction.md) | Async HTTP deduplication | Shared requests, authentication boundaries, cancellation and retries |
| [CF-002](tasks/cf-002/README.md) | Microblog REST pagination | Signed cursors, legacy API, stable ties, filters, row and VM instruction budgets |
| [CF-003](tasks/cf-003/instruction.md) | python-dotenv modernization | Shared file editing and loading, upstream compatibility, rollback and interpolation |
| [CF-004](tasks/cf-004/README.md) | NetworkX graph optimization | 48 graph workloads, work budgets, peak allocations and shortest-path regressions |
| [CF-005](tasks/cf-005/README.md) | TTL and LRU cache repair | Clock boundaries, replacement, invalidation, eviction and threaded access |

CF-002, [CF-003](tasks/cf-003/README.md), CF-004 and CF-005 build pinned upstream repositories and require Docker for validation. The graph budgets detect specific regressions without proving asymptotic complexity. The threaded cache test exercises concurrent calls without proving atomicity under every schedule.

## Run the demo

From this directory with Python 3.13 or 3.14 and uv installed, run

```sh
uv run python codeforge.py tasks list
uv run python codeforge.py validate cf-001
uv run python codeforge.py validate all
```

On the original Windows setup you can use `.\.venv\Scripts\python.exe` in place of `uv run python`. Local validation executes trusted code in temporary directories. Never use it for untrusted submissions.

Open results.json for individual test logs. Starters and faulty variants should score 0. The reference and a valid variation should score 1. Infrastructure failures should fail QA. CF-002 also replays a single independent AI submission. Validation does not call a model.

## Container demo

With Docker running, execute `./smoke.ps1` in PowerShell. The CF-001 build downloads HTTPX. For each task the script checks a starter reward of 0 and a reference reward of 1 in separate containers with networking disabled. Expected starter failures appear in the console. CF-002 runs its external scorer without mounts. The smoke script mounts trusted fixtures. Use the CodeForge score command for candidate submissions.

For Harbor on Linux with Docker, try

```sh
uv run --extra runner harbor run -p tasks/cf-001 -a oracle
```

## Design and limitations

Only the environment directory enters each Docker build. Direct Harbor runs and smoke tests are for trusted development fixtures. The verifier uses HTTPX MockTransport and an event gate to keep requests in flight while other callers join. It checks observed HTTP traffic and caller results. The finite scheduling window assumes a responsive event loop. The repository contains public checks. CodeForge isolates scoring from the agent as described below.

The reference stores a task per URL and token on one event loop. Waiting with asyncio.wait lets each caller cancel independently. A completion callback observes abandoned errors and removes only the matching task, so a late callback cannot remove a newer retry.

This exercise uses the [HTTPX 0.28.1 release](https://github.com/encode/httpx/tree/0.28.1) as a dependency. The gateway defect is synthetic. The upstream tag revision is recorded in task.toml for provenance. The base image and transitive dependencies can change.

## Add a challenge

For a standalone exercise, follow the CF-001 layout. Repository-backed exercises have dedicated validation paths in codeforge.py. Keep the verifier out of the image. Run local validation and the Docker smoke script. CI discovers all five tasks automatically.

## CF-001 baseline on December 15, 2026

Python 3.13 and 3.14 matched all five fixture expectations. Docker returned 0 for the starter and 1 for the reference. Harbor 0.28.0 on Windows with Docker Desktop completed one oracle trial with reward 1.0 and zero exceptions in 16 seconds. This measures reference correctness only.

To repeat the Harbor run in the configured Windows environment, use

```powershell
.\.venv\Scripts\harbor.exe run -p tasks/cf-001 -a oracle
```

## Run an agent with Harbor

Use Docker Desktop with Linux containers or Docker on Linux. From the project
directory install the runner and test the local baselines.

```sh
uv sync --extra runner
uv run --extra runner python codeforge.py run cf-001 --agent oracle
uv run --extra runner python codeforge.py run cf-001 --agent nop
uv run --extra runner python -m unittest test_runner
```

The oracle applies the reference solution. The nop agent leaves the starter
unchanged. The integration test uses scripted provider responses and real
Docker trials. It requires no API credits.

For a live run, set OPENAI_API_KEY or ANTHROPIC_API_KEY in the host environment.
Replace MODEL_ID with a tool-capable model ID from that provider, without a
provider prefix. Each command starts one billable trial.

```sh
uv run --extra runner python codeforge.py run cf-002 --agent openai --model MODEL_ID
uv run --extra runner python codeforge.py run cf-003 --agent anthropic --model MODEL_ID
```

The host runs a Harbor agent using LiteLLM. Task instructions and command
results go to the selected provider. Shell commands run in /app inside
Docker. Compose disables container networking on all five tasks. Use the
Docker backend only. The runner checks for loopback-only networking before
the agent starts. The task timeout applies alongside a 30-turn limit,
a default of 4096 output tokens per response and 60 seconds per shell command.

Each trial prints its jobs directory. Exit codes are 0 for a pass, 1 for
a rejected solution and 2 for a runner error or invalid arguments.

- summary.json records status, reward, provider, model and added, modified
  or deleted regular Python files under /app. The changed field refers to
  the target module only.
- changes.patch shows the target module's net diff before verification
  (256 KiB snapshot limit). Temporary edits that were undone are omitted.
- events.jsonl timestamps Harbor lifecycle events.
- agent/execution.jsonl records AI turns, token usage, commands, exit codes
  and up to 12,000 characters per output stream per command.
- result.json and trial.log contain Harbor's execution records. Read summary.json for the host verdict.

Keep jobs private. Logs and patches can contain source code or sensitive
output. Only use trusted tasks and review model-generated submissions.
## Grading boundary

For CF-001 through CF-005, run, oracle and benchmark disable Harbor verification.
The runner captures only the configured target module and grades that submission
after the trial. Other edits appear in the inventory and do not enter the scorer.
Use the same grader directly with UTF-8 source on stdin (64 KiB maximum).

    python codeforge.py score cf-001 < tasks/cf-001/solution/gateway.py

The example uses a POSIX shell. In PowerShell, pipe Get-Content -Raw into Python.
The host builds a clean task image and uses its immutable ID. Fresh offline
containers receive public operation adapters and inputs. Host assertions,
expected outputs, fixtures and solution directories stay outside those containers.
CF-001 uses random credentials and request paths. CF-003 checks shared code
boundaries and compares observations against a separate pristine process.
CF-002, CF-004 and CF-005 use their task-specific external scorers.
The host ignores reward files and the Harbor verifier result. Missing or
invalid verdicts are errors. New templates need an external grader registered
in grading.py before trials can run.

This protects the grading decision from edits to the agent filesystem. It
does not make public source secret or prove arbitrary hostile Python safe.
Adapters and inputs are observable during grading. A submission can attempt
to fabricate observations. The external probes cover selected behaviors
and do not replace the full trusted regression suites. Keep unpublished cases
on the host, restrict access to jobs and use isolated disposable workers for
untrusted workloads. Direct Harbor, smoke and validate paths must only run
trusted fixtures.

## Automated assurance

    python -m pip install coverage httpx==0.28.1
    python -m coverage run -m unittest test_config test_commands test_framework test_reporting
    python -m coverage report
    python codeforge.py build all
    python check_submissions.py
    python check_builds.py

The coverage gate is 85% aggregate statement coverage across all six runtime
modules in pyproject.toml. Docker acceptance tests are separate from this
measurement. Install the runner extra and run python -m unittest test_runner
for scripted provider trials without paid model calls.

The submission matrix checks an oracle, an alternative, hard-coded behavior,
partial behavior, a regression, empty input, invalid syntax and a bypass attempt
for each task. Build comparisons use two uncached builds by default. Add
--cached to allow layer reuse. The comparison includes Python version, installed
distribution versions and SHA-256 hashes under /app excluding Git and Python
test caches. It does not compare image bytes, package contents outside /app,
file ownership or timestamps. Raw results are in qa-results/.

CI audits the resolved runner and framework environment on both Python versions,
scans the five built images for OS and application vulnerabilities, and uploads
reports. Scan failures require review. See [local QA evidence](reports/qa.json)
for measured results and outstanding checks.

## Command line

From the checkout, install the command with `python -m pip install -e ".[runner]"`.
You can also use `python codeforge.py` in place of `codeforge`.
Building images requires Docker. Oracle, run and benchmark use Harbor with Docker.

```sh
codeforge tasks info cf-001
codeforge tasks create cf-006
codeforge build cf-001
codeforge oracle cf-001
codeforge run cf-001 --agent nop
codeforge benchmark --all
codeforge benchmark cf-001 cf-002 --agent oracle
codeforge report --format json --output report.json
codeforge report --format markdown
codeforge clean --task cf-001
```

Build and oracle also accept `all`. Benchmarks run sequentially and default to
the oracle. Use the printed batch ID with `report --benchmark ID` or
`clean --benchmark ID`. Reports include completed jobs, including errors.
CSV exports one row per job. Markdown and JSON also include success rates.
Exit codes are 0 for success, 1 for a failed evaluation and 2 for an error.

Clean previews matching job directories. Add `--yes` to remove them, including
their logs and patches. With no filters this covers all completed jobs.
Task sources, unfinished jobs and Docker images remain in place.

## Configure AI runs

Set positive integers in each task.toml under [metadata.budget].
The defaults preserve the previous maximum across 30 turns.

    [metadata.budget]
    max_tokens = 4096
    max_output_tokens = 122880

Override either setting for one run with --max-tokens (per response)
or --max-output-tokens (entire run). The agent requests at most the
remaining allowance and stops with an error if another turn would exceed it.
Input tokens are tracked separately. The effective limits appear in summary.json.

## Create a Python task

    python codeforge.py tasks create cf-006
    python codeforge.py tasks list
    python codeforge.py validate cf-006

The command copies templates/python into a new directory and refuses to
overwrite existing tasks. Replace the example instructions, starter, solution,
tests and fixture substitutions together. Keep module relative to /app.
For upstream work, replace the synthetic origin with repository, commit
(full lowercase SHA), license and attribution fields. Listing checks metadata,
resource limits, budgets and required files without Docker. Only validate
trusted tasks because local QA can execute their code.

See Automated assurance for the complete offline suite.

## Benchmark reports

    python codeforge.py benchmark --all --attempts 3
    python codeforge.py report --benchmark ID --k 3 --format markdown --output benchmark.md
    python codeforge.py report --benchmark ID --format csv --output runs.csv
    python codeforge.py report --benchmark ID --format csv --summary --output totals.csv
    python codeforge.py report --benchmark ID --format json --output benchmark.json

Replace ID with the printed benchmark identifier. The default oracle uses no
API credits. With an AI agent, each attempt can incur charges. Omit the ID
filter to compare local history across agents and models, including any
scripted test-model runs. Use --task cf-001 for a single task.

Success rate counts passes divided by graded trials. Errors are listed
separately. Pass@k estimates the probability of at least one pass in k draws
without replacement from n graded attempts with c passes. The estimator is
1 - C(n-c,k)/C(n,k), averaged equally over eligible task, agent and model
combinations. Pass@1 uses the same method. Eligible counts exclude combinations
with fewer than k attempts. Compare equivalent task sets and budgets.

Duration includes setup, grading and teardown. Agent time measures the agent
phase. Docker cgroup v2 CPU seconds cover that phase including measurement
overhead. CPU percent is relative to one core. Peak bytes measure the container
high-water mark through agent completion, including setup. Host inference
and subsequent verification are outside these resource measurements.

API calls count attempted model requests. Token counts come from responses.
USD estimates use LiteLLM response pricing or its model cost calculator.
Missing prices, unsupported counters and older runs without measurements
leave blank fields. Totals sum available data only. Check priced_runs before
using cost totals. Simulated prices are for testing only.
