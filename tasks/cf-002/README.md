# CF-002 · Microblog user directory

[Microblog](https://github.com/miguelgrinberg/microblog/tree/a975ef64864354867c88e0ed3a17ba7d17dca752)
by Miguel Grinberg, MIT. Docker BuildKit checks out the full pinned Git tree
and retains LICENSE. This is a CodeForge feature exercise. The upstream
application already implements bearer authentication and legacy pagination
in app/api/users.py. No upstream defect is claimed.

The build installs 41 pinned Python runtime packages for the SQLite task,
instead of installing upstream's historical development and deployment stack.
The Python base is pinned by digest. Build-time packaging tools and package
artifacts are not hash locked. The public prepare.py script adds the mode
switch, replaces the demo fallback secret with per-process randomness and
declares two indexes for db.create_all(). Existing production databases
would require migrations and a stable deployment secret. No live service,
production database or actual account is used.

## Run from the repository root

With Docker Desktop in Linux-container mode and Python 3.13 or 3.14, run

```powershell
.\.venv\Scripts\python.exe codeforge.py validate cf-002
Get-Content -Raw results.json | ConvertFrom-Json
Get-Content -Raw tasks/cf-002/solution/alternative.py | .\.venv\Scripts\python.exe codeforge.py score cf-002
```

The last command accepts a single UTF-8 source file on stdin up to 64 KiB.
Use byte-preserving input for non-ASCII submissions. A successful score
returns exit 0, a failed candidate returns 1, and a bridge startup failure
returns 2. Docker build failures stop before scoring. Avoid piping untrusted
code into a shell interpreter. The scorer never imports the submitted module
on the host.

Read [the contract](instruction.md) before opening the solutions. Only expose
that document and the environment image to an agent. Upstream's four model
tests run during the build. The scored requests use Flask's test client and
the real token auth, models and routes. The authenticated fixture must contain
a user, so an unmatched filter exercises the empty result case. The external
verifier checks legacy metadata, links and privacy, all 100 sizes, malformed
inputs, secret rotation, duplicate keys, direction, filters, terminal pages,
deleted rows and deep seeks. A sparse dataset supplies a signed boundary,
then the full 20,000 rows are restored before the measured request. The
boundary is at rank 15,000 in either direction.

## Why two seeks

An equality on the timestamp expression and a range on id locate the rest
of a tie. Ordering that query by id alone avoids a temporary SQLite sort.
Only if the first query leaves capacity does the second seek go to a
different timestamp. Both share the same limit + 1 budget. The verifier
counts materialized rows separately from total VM instructions. The one
additional row permitted is the authenticated principal.

## Evaluation and isolation

* Use codeforge.py score cf-002 for an individual submission. The Docker
  container has a read-only root, 32 MiB temporary filesystem, no host
  mounts, no Docker socket, no network, UID/GID 10001, all capabilities
  dropped, no privilege escalation, one CPU, 512 MiB memory, 64 processes,
  and an 80-second watchdog. Containers use --rm with forced cleanup on
  abnormal exit. Source arrives via stdin after startup.
* The host owns the assertions and computes rewards. It stores only fixed
  diagnostic labels and counters during QA. The public bridge receives
  synthetic requests and runs in the candidate process. Its telemetry is
  not tamper-proof. Source repository readers can inspect all fixtures.
  For secret evaluations distribute only the build image and instruction
  file, and keep the scorer and solutions on an access-controlled host.
  Do not run actively hostile submissions on a shared developer machine.
* Use Docker as the Harbor backend. This host cannot enforce Harbor's
  built-in egress policy. The task's Docker Compose file sets network_mode
  to none and both shell scripts require a loopback-only environment.
  Other Harbor backends may ignore Compose. Do not use them for this task.
  Harbor test.sh is for trusted compatibility checks only. Harbor supplies
  tests and writes rewards inside its environment. This path does not offer
  the host-side scorer's separation. The configured storage limit is a Harbor
  request. The Docker scorer bounds writable scratch space independently.
* The CI pip-audit step checks the locked Python runtime against package
  advisories. It does not assess the OS, upstream source, or build tools.
  Use a dedicated isolated runner for untrusted CI changes.
* The blind trial is a single independent source-only AI attempt. It was
  given the contract, public stub and pinned upstream source with no verifier
  feedback. The unchanged submission is preserved for replay. Its expected
  score in QA records the observed outcome. It is not a model success-rate
  estimate. The alternate passing implementation is separately authored.
