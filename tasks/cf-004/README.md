# CF-004 Graph algorithm optimization

[Candidate instructions](instruction.md) and [task metadata](task.toml)
define the public contract. The task adds a CodeForge module to
[NetworkX 3.4.2](https://github.com/networkx/networkx/tree/2acf1590f82757c01a57b81b8c5dfb79e60aa416).
The checkout retains the NetworkX developers' BSD-3-Clause license.
The original slow implementation is a CodeForge exercise.

## Run and inspect

Use Docker with Linux containers, BuildKit and Python 3.13 or 3.14 on
the host. Run from the repository root. The first build fetches the
pinned image, upstream Git revision and dependencies.

```powershell
python codeforge.py validate cf-004
Get-Content -Raw tasks/cf-004/solution/challenge.py | python codeforge.py score cf-004
```

Validation writes results.json and fails on an unexpected reward. Each case
records the individual checks reached, the last workload, performance data
and the first failure. Validation repeats the reference and retries an infrastructure failure once,
retaining the first error in the report.
Compare starter and oracle under benchmarks.chain-256. The comparison
field uses the exact baseline of 256 * 255 / 2 adjacency reads. The starter
performs one read per hop from each starting vertex. The measured starter
must fail the tenfold improvement gate. Scoring stops at the first failure
to bound the cost of inefficient submissions.

The score command accepts one UTF-8 Python module up to 65536 bytes on
stdin and prints JSON. Exit codes 0, 1 and 2 mean accepted, rejected and
infrastructure failure respectively. An image build or container startup
failure yields a null reward. A submission that stops replying after startup,
exceeds the watchdog or fails a mandatory workload gets zero.

## Correctness and performance

The slow function starts a separate search at each node. Reversing edges
turns each path to the target into a path from the target of equal length.
One breadth-first traversal assigns the shortest distance on first visit.
Unseen nodes retain None. Building predecessor lists and processing the
queue takes O(V + E) time and auxiliary space. The alternative remaps labels
to integers before calling NetworkX so None is a valid input label.

| Check | Coverage |
| --- | --- |
| Baseline equivalence | Independent forward searches on small graphs, including every target in a seeded graph |
| Edge cases | Empty and missing targets, None, mixed labels, duplicate edges, cycles, loops, unreachable nodes and input preservation |
| Growth and memory | Chains of 256, 512, 1024, 2048 and 4000 nodes, branching shortcuts, a star, disconnected cycles, a sparse graph, a dense graph and a DAG |
| Target independence | Interior, last, absent and nonnumeric targets on large inputs |
| Compatibility | The full upstream shortest-path test directory, including NumPy tests, during image construction and trusted smoke tests |

There are 48 workloads including 13 instrumented graphs. The host computes
large answers independently using integer indices and reverse traversal.
Each measured call records adjacency reads, node and edge visits, executed
submission lines, peak traced Python bytes, elapsed seconds, CPU seconds
and CPU time as a percentage of elapsed time. Timing includes instrumentation
and is diagnostic. Deterministic work and allocation budgets decide acceptance.
The bridge allows extra operations on the 256-node baseline so the full
starter comparison can be recorded. The host still applies the public limits.

The fixtures exercise wrong direction, depth-first traversal, missing and
None targets, input mutation, fixed answers, incorrect large nonzero targets,
direct and copied quadratic scans, repeated edge scans and excess allocation.
The empty module and a premature success exit must also fail. The two
independent valid solutions must pass.

## Isolation and limits

The external scorer builds from the environment directory only. Each
submission runs in a new non-root container with a read-only filesystem,
no host mounts, no external network, dropped capabilities, no privilege
escalation, one CPU, 512 MiB memory, 64 processes and a 90-second watchdog.
The agent task declares 2048 MiB storage and a 900-second timeout.
The scorer passes the module and graph inputs to a public bridge. Expected
answers, test generation, reference code and reward decisions stay outside.
The upstream regression layer may be cached. To rerun it directly use

```sh
docker build -t codeforge-cf-004 tasks/cf-004/environment
docker run --rm --network none codeforge-cf-004 python -m pytest -p no:cacheprovider -q -rs networkx/algorithms/shortest_paths/tests
```

Use the mounted test.sh and solve.sh only for trusted installed-image smoke
tests. They produce upstream JUnit XML, benchmark JSON, results JSON and
reward.txt in /logs/verifier. The external scorer is the submission path.

Finite work budgets cannot prove asymptotic complexity. The public bridge
shares a Python process with the submission. Native library work, deliberate
telemetry manipulation and allocations outside tracemalloc are limitations.
The hard-expert rating is provisional pending independent agent trials.
