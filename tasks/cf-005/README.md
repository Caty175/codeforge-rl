# CF-005 Cache invalidation and expiration

[Candidate contract](instruction.md) | [Metadata](task.toml) | [Upstream revision](https://github.com/tkem/cachetools/tree/c403f9f4185e58090b904c1915345b9ba46d5a08)

This task adds a deliberately broken adapter to Cachetools 5.5.2, MIT,
copyright 2014-2025 Thomas Kemmer. The defect is original to CodeForge.
The pinned checkout retains its LICENSE, source and upstream tests.
Inspection confirmed that TLRUCache supports a per-entry time-to-use
function and an injected timer. The adapter adds validation, a small public
API and atomic access. The difficulty label is provisional pending agent trials.

## Reproduce

Use Python 3.13 or 3.14 and Docker with Linux containers and BuildKit.
Run from the repository root. The first build needs GitHub and Docker Hub.
There are no extra runtime packages. The base image is pinned by digest.

```powershell
python codeforge.py validate cf-005
Get-Content -Raw tasks/cf-005/solution/challenge.py | python codeforge.py score cf-005
```

Validation builds the image, checks upstream unittest discovery during the
build and starts a fresh container per case. Docker can reuse a verified
build layer. Run the following to repeat upstream discovery without caching.

```sh
docker build --no-cache -t codeforge-cf-005 tasks/cf-005/environment
docker run --rm --network none codeforge-cf-005 python -m unittest discover -s tests -t .
```

Validation writes results.json in the repository root and exits nonzero
on a mismatch. The score command accepts one UTF-8 module on stdin, up to
65536 bytes, and prints JSON. Exit codes 0, 1 and 2 indicate acceptance,
rejection and infrastructure failure respectively. A null reward means
the environment failed to build or start. A missing reply after startup,
malformed submission or submission timeout fails the evaluation.

## Coverage

| Requirement | Checks |
| --- | --- |
| Live values, misses and invalidation | Object identity, falsey values, tuple and frozen keys, defaults, repeated removal and instance isolation |
| Clock and expiration | Controlled fractional deadlines, exact boundaries, non-sliding reads, replacement and nonpositive TTL |
| Capacity and eviction | Invalid types, six sizes from 1 through 13, hit and replacement recency, expired entries before live LRU |
| Concurrent operations | Eight workers and two overlapping writes with a paused first clock read |
| Regression | Upstream package suite and 2,100 deterministic operations against an independent ordered dictionary model |

The overlapping writes use the same key. If the first write resumes with
an old timestamp and overwrites the later live value, the final read
returns a miss. Neither legal serial order permits that miss. The probe
allows 150 ms for a competing writer. It cannot prove atomicity under
all schedules.

The reference uses TLRUCache with a time-to-use function and a lock around
each operation. Wrapping values in tuples distinguishes a stored None from
a miss. Nonpositive writes explicitly remove existing entries. The separate
OrderedDict alternative scans deadlines while holding a lock. Both must
pass. The starter, empty module, premature success exit and the mutations
in fixtures.json must fail. The reference is repeated to check stability.

## Isolation

Use the host score command for submissions. Only the bridge, source and
operation requests enter the container. Expected answers, test generation,
reference files and reward decisions stay on the host. The candidate runs
as UID 10001 with no mounts, no external network, a read-only filesystem,
no extra capabilities, one CPU, 512 MiB memory, 64 processes and a
30-second watchdog. The task declares 2048 MiB storage for the agent.
The scorer grants no writable disk volume. Container cleanup uses --rm
and forced removal on abnormal termination.

The installed test.sh and solve.sh paths support trusted smoke checks.
They share the execution environment with the candidate and must not be
used as the security boundary for untrusted scoring. The public bridge
can be inspected by submissions. Finite tests and container isolation
cannot rule out every tailored implementation or malicious submission.
