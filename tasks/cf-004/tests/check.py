"""CF-004 host verifier. Candidate Python executes only inside Docker."""
from collections import deque
import json
from pathlib import Path
import random
import subprocess
import sys
import threading
import uuid


def workloads():
    yield "empty", [], [], None
    yield "missing", [1], [[]], None
    yield "None target", [None, "a", ["b"]], [[0], [0], []], 0
    yield "duplicates", ["a", "b", "c", None], [[1, 1], [1, 2], [], []], 1
    yield "cycles", list(range(6)), [[1, 3], [2], [3], [0], [5], [4]], 3
    rng = random.Random(59)
    rows = [rng.choices(range(30), k=3) for _ in range(30)]
    for target in range(30):
        yield f"seeded-{target}", list(range(30)), rows, target
    for n in (256, 512, 1024, 2048, 4000):
        rows = [[]] + [[i-1] for i in range(1, n)]
        yield f"chain-{n}", list(range(n)), rows, 0
    yield "branching", list(range(n)), [r + [i//2, i-2] if i >= 2 else r
                                       for i, r in enumerate(rows)], 0
    yield "middle", list(range(n)), rows, 1937
    yield "missing-large", list(range(n)), rows, None
    yield "star", list(range(n)), [[n-1] for _ in range(n)], n-1
    yield "disconnected", [None] + [["key", i] if i % 2 else str(i) for i in range(1, n)], [
        [(i+1) % 2000 + (i//2000)*2000] for i in range(n)], 0
    yield "sparse", list(range(n)), [rng.choices(range(n), k=4) for _ in range(n)], 3129
    yield "dense", list(range(128)), [list(range(128)) for _ in range(128)], 83
    yield "dag", list(range(1600)), [rng.choices(range(i), k=3) if i else []
                                    for i in range(1600)], 5


def expected(rows, target):
    result = [None] * len(rows)
    if target is None:
        return result
    if len(rows) <= 30:
        # Independent forward searches reproduce the starter on small inputs.
        for start in range(len(rows)):
            queue = deque([(start, 0)])
            seen = {start}
            while queue:
                node, depth = queue.popleft()
                if node == target:
                    result[start] = depth
                    break
                for dest in rows[node]:
                    if dest not in seen:
                        seen.add(dest)
                        queue.append((dest, depth + 1))
        return result
    parents = [[] for _ in rows]
    for i, edges in enumerate(rows):
        for dest in edges:
            parents[dest].append(i)
    result[target] = 0
    queue = deque([target])
    while queue:
        node = queue.popleft()
        for parent in parents[node]:
            if result[parent] is None:
                result[parent] = result[node] + 1
                queue.append(parent)
    return result


def check(label, rows, target, answer, m):
    if isinstance(answer, str):
        return answer if answer in {"input modified", "wrong result keys", "candidate exception",
            "reads budget exceeded", "nodes budget exceeded", "edges budget exceeded",
            "lines budget exceeded"} else "invalid reply"
    if (not isinstance(answer, list) or any(x is not None and type(x) is not int for x in answer)
            or answer != expected(rows, target)):
        return "incorrect distances"
    if not isinstance(m, dict) or set(m) != {
            "reads", "edges", "nodes", "lines", "cpu_sec", "wall_sec", "peak_bytes"}:
        return "invalid measurements"
    for key, value in m.items():
        if type(value) not in (float, int) or not 0 <= value <= 10**15:
            return "invalid measurements"
        if not key.endswith("_sec") and type(value) is not int:
            return "invalid measurements"
    n = len(rows)
    if n >= 128:
        if not m["peak_bytes"] or m["peak_bytes"] >= 12 * 1024**2:
            return "allocation budget exceeded"
        if label == "chain-256" and m["reads"] * 10 > n * (n-1) // 2:
            return "insufficient improvement"
        if n == 4000 and m["reads"] > 16000:
            return "adjacency budget exceeded"
        budget = 16 * (n + sum(map(len, rows)))
        if max(m["nodes"], m["edges"], m["reads"]) > budget or m["lines"] > 10*budget:
            return "linear work budget exceeded"
    return "pass"


def evaluate(proc, source, report):
    proc.stdin.write(json.dumps(source).encode() + b"\n")
    for label, keys, rows, target in workloads():
        n = len(rows)
        edges = sum(map(len, rows))
        limit = 16*(n+edges) if n >= 128 else 0
        if label == "chain-256":
            limit = 65536  # allow measuring the complete starter before scoring
        report["stage"] = label
        proc.stdin.write(json.dumps([keys, rows, target, limit]).encode() + b"\n")
        proc.stdin.flush()
        line = proc.stdout.readline(131073)
        if not line.endswith(b"\n"):
            raise ValueError
        reply = json.loads(line)
        if not isinstance(reply, list) or len(reply) != 2:
            raise ValueError
        answer, metrics = reply
        status = check(label, rows, target, answer, metrics)
        report["tests"][label] = status
        if label == "chain-256" and isinstance(metrics, dict):
            reads = metrics.get("reads")
            if type(reads) is int and 0 <= reads <= 10**12:
                baseline = n * (n - 1) // 2
                report["comparison"] = dict(workload=label, baseline_reads=baseline,
                                            candidate_reads=reads,
                                            reduction_percent=round(100*(1-reads/baseline), 3))
        if status == "invalid measurements":
            raise ValueError
        if limit and isinstance(metrics, dict):
            safe = {k: v for k, v in metrics.items()
                    if k in {"reads","edges","nodes","lines","cpu_sec","wall_sec","peak_bytes"}
                    and type(v) in (int,float) and 0 <= v <= 10**15}
            if safe.get("wall_sec", 0) > 0:
                safe["cpu_percent"] = round(100 * safe.get("cpu_sec", 0) / safe["wall_sec"], 2)
            report["benchmarks"][label] = dict(vertices=n, edge_count=edges, **safe)
        if status != "pass":
            break
    proc.stdin.close()
    status = proc.wait()
    report["exit_code"] = status
    report["reward"] = int(status == 0 and all(v == "pass" for v in report["tests"].values()))


def score(image, source, installed=False):
    name = "cf004-" + uuid.uuid4().hex
    cmd = [sys.executable, "-u", "/opt/bridge.py"] if installed else [
        "docker", "run", "--rm", "-i", "--name", name, "--network", "none",
        "--read-only", "--user", "10001:10001", "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges", "--cpus", "1", "--memory", "512m",
        "--memory-swap", "512m", "--pids-limit", "64", image, "python", "-u", "/opt/bridge.py"]
    report = dict(reward=None, tests={}, benchmarks={}, stage="startup")
    expired = threading.Event()
    with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL) as proc:
        def stop():
            expired.set()
            proc.kill()

        timer = threading.Timer(90, stop)
        timer.start()
        try:
            if proc.stdout.readline(32).strip() != b"ready":
                raise ValueError
            report["stage"] = "import"
            evaluate(proc, source, report)
        except (OSError, ValueError, RecursionError):
            if report["stage"] == "startup":
                report["error"] = "container startup failed"
            else:
                report.update(reward=0, error="submission stopped or invalid reply")
        finally:
            timer.cancel()
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            if not installed and proc.returncode != 0:
                subprocess.run(["docker", "rm", "-f", name], capture_output=True, timeout=15)
        if expired.is_set():
            report.update(reward=None if report["stage"] == "startup" else 0, error="timeout")
    return report


if __name__ == "__main__":
    result = score(None, None, installed=True)
    root = Path("/logs/verifier")
    (root / "benchmark.json").write_text(json.dumps(result["benchmarks"]))
    (root / "results.json").write_text(json.dumps(result))
    if result["reward"] is None:
        sys.exit(2)
    (root / "reward.txt").write_text(str(result["reward"]))
