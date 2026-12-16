"""Trusted scoring process. The container receives only requests and candidate code."""
import json
from pathlib import Path
import random
import subprocess
import sys
import threading
import uuid


def traces():
    for size in (0, -1, True, False, 1.5, "3", None, "subclass"):
        yield f"capacity {size!r}", [size, []], "ValueError"
    yield "identity and isolation", [2, "identity"], [True, True]
    yield "missing defaults", [1, [[0, "get", "a", 7], [0, "get", "b"]]], [7, None]
    yield "fractional deadline", [1, [
        [0.25, "put", "a", False, 0.5], [0.5, "get", "a", 1],
        [0.75, "get", "a", 1]]], [None, False, 1]
    yield "non sliding", [1, [
        [0, "put", 1, None, 10], [1, "get", 1, 9],
        [10, "get", 1, 9]]], [None, None, 9]
    yield "invalidate", [2, [
        [0, "put", [1], 3, 5], [0, "put", "b", 2, 5],
        [0, "invalidate", [1]], [0, "invalidate", [1]],
        [0, "get", [1]], [0, "get", "b"]]], [None]*5 + [2]
    for ttl in (0, -1):
        yield f"remove {ttl}", [1, [
            [0, "put", 1, 2, 3], [1, "put", 1, 3, ttl],
            [1, "get", 1]]], [None]*3
    for label, action in (("hit", [1, "get", 1]), ("replace", [1, "put", 1, 4, 9])):
        yield label + " recency", [2, [
            [0, "put", 1, 1, 5], [0, "put", 2, 2, 8], action,
            [2, "put", 3, 3, 8], [2, "get", 2], [2, "get", 1],
            [5, "get", 1], [10, "get", 1]]], (
                [None, None, 1, None, None, 1, None, None] if label == "hit"
                else [None, None, None, None, None, 4, 4, None])
    yield "expired before live", [2, [
        [0, "put", 1, 1, 8], [0, "put", 2, 2, 1],
        [1, "put", 3, 3, 8], [1, "get", 1], [1, "get", 2],
        [1, "get", 3]]], [None]*3 + [1, None, 3]
    for size in (1, 2, 3, 5, 8, 13):
        ops = [[0, "put", k, k, 1] for k in range(size + 1)]
        ops += [[0, "get", k] for k in range(size + 1)]
        yield f"limit {size}", [size, ops], [None]*(size+2) + list(range(1, size+1))
        yield f"model {size}", *model(size)
    yield "overlapping writes", ["race", []], "late"
    yield "shared cache", ["threads", []], [[True]*8, list(range(8))]


def model(size):
    rng = random.Random(5000 + size)
    live, ops, expected = {}, [], []
    now = 0
    for _ in range(350):
        now += rng.choice([0, 0, 0.25, 1])
        live = {k: v for k, v in live.items() if v[1] > now}
        key = rng.randrange(size + 3)
        method = rng.choice(["put", "put", "get", "get", "invalidate"])
        op = [now, method, key]
        previous = live.pop(key, None)
        result = None
        if method == "get":
            op.append("miss")
            result = "miss"
            if previous is not None:
                live[key] = previous
                result = previous[0]
        elif method == "put":
            value = rng.choice([False, None, 0, "", {"v": [1]}, key])
            ttl = rng.choice([-1, 0, 0.5, 2, 10, 50])
            op.extend([value, ttl])
            if ttl > 0:
                live[key] = (value, now + ttl)
                if len(live) > size:
                    del live[next(iter(live))]
        ops.append(op)
        expected.append(result)
    return [size, ops], expected


def score(image, source, installed=False):
    bridge = Path(__file__).with_name("bridge.py").read_text()
    name = "cf005-" + uuid.uuid4().hex
    cmd = [sys.executable, "-u", "-c", bridge] if installed else [
        "docker", "run", "--rm", "-i", "--name", name, "--network", "none",
        "--read-only", "--user", "10001:10001", "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges", "--cpus", "1", "--memory", "512m", "--memory-swap", "512m",
        "--pids-limit", "64", image, "python", "-u", "-c", bridge]
    results = {}
    ready = False
    label = "loading"
    expired = threading.Event()

    def stop():
        expired.set()
        proc.kill()

    with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL) as proc:
        timer = threading.Timer(30, stop)
        timer.start()
        try:
            if proc.stdout.readline(32).strip() != b"ready":
                return dict(reward=None, error="container startup", tests=results)
            ready = True
            proc.stdin.write(json.dumps(source).encode() + b"\n")
            for label, request, expected in traces():
                proc.stdin.write(json.dumps(request).encode() + b"\n")
                proc.stdin.flush()
                line = proc.stdout.readline(65537)
                if not line.endswith(b"\n"):
                    raise ValueError("invalid reply")
                actual = json.loads(line)
                passed = json.dumps(actual, sort_keys=True) == json.dumps(expected, sort_keys=True)
                results[label] = "pass" if passed else "unexpected result"
            proc.stdin.close()
            status = proc.wait()
            if expired.is_set():
                return dict(reward=0, tests=results, error="submission timed out")
            ok = status == 0 and all(v == "pass" for v in results.values())
            return dict(reward=int(ok), tests=results, exit_code=status)
        except (OSError, ValueError, RecursionError):
            error = "submission stopped or invalid reply" if ready else "startup failed"
            if expired.is_set():
                error = "submission timeout" if ready else "startup timeout"
            return dict(reward=0 if ready else None, tests=results, stage=label, error=error)
        finally:
            timer.cancel()
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            if not installed and proc.returncode != 0:
                subprocess.run(["docker", "rm", "-f", name], capture_output=True, timeout=15)


if __name__ == "__main__":
    report = score(None, None, installed=True)
    root = Path("/logs/verifier")
    (root / "results.json").write_text(json.dumps(report))
    if report["reward"] is None:
        sys.exit(2)
    (root / "reward.txt").write_text(str(report["reward"]))
