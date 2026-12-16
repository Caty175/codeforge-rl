"""Host-side CF-002 verifier. Never import the candidate on the host."""
import json
from contextlib import suppress
from pathlib import Path
import re
import subprocess
import sys
import threading
import uuid


def require(ok, label):
    if not ok:
        raise AssertionError(label)


def contract(proc, metrics):
    def get(query, status=200, **options):
        proc.stdin.write(json.dumps(dict(query=query, **options)) + "\n")
        proc.stdin.flush()
        reply = proc.stdout.readline(65537)
        require(reply.endswith("\n"), "invalid response")
        code, body, stats = json.loads(reply)
        require(code == status, f"expected HTTP {status}")
        require(isinstance(body, dict) and isinstance(stats, dict)
                and type(stats.get("steps")) is int and 0 <= stats["steps"] <= 500100
                and type(stats.get("rows")) is int and stats["rows"] >= 0
                and type(stats.get("forbidden")) is bool, "invalid telemetry")
        if status != 200:
            require(body.get("error") == {400: "Bad Request", 401: "Unauthorized"}[status],
                    "JSON error")
        elif "page" not in query:
            limit = int(query.get("limit", 20))
            require(set(body) == {"items", "next_cursor"}, "response keys")
            require(not stats["forbidden"], "offset or count")
            require(stats["rows"] <= limit + 2, "overfetch")  # one auth row
            token = body["next_cursor"]
            require(token is None or isinstance(token, str)
                    and re.fullmatch(r"[A-Za-z0-9_.~=-]+", token), "cursor encoding")
        return body, stats

    get({"mode": "cursor"}, 401, auth=False, reset=[123, "mixed"])
    legacy, _ = get({"page": 2, "per_page": 5})
    require(legacy["_meta"] == dict(page=2, per_page=5, total_pages=25, total_items=123)
            and len(legacy["items"]) == 5 and set(legacy["_links"]) == {"prev", "next", "self"}
            and all("email" not in item and "token" not in item for item in legacy["items"]),
            "legacy pagination")
    metrics["legacy"] = True
    default, _ = get({"mode": "cursor"})
    require(len(default["items"]) == 20 and default["next_cursor"], "default limit")
    for size in range(1, 101):
        page, _ = get({"limit": size})
        require(len(page["items"]) == size and page["next_cursor"], "valid limit")
    for value in ["", "-1", "0", "101", "1.5", "+1", "true", " 1", "９", "9"*6000]:
        get({"limit": value}, 400)
    for query in ["limit=1&limit=2", "mode=cursor&x=1", "mode=cursor&page=1",
                  "per_page=3&limit=2", "mode=x", "initial=aa", "initial=2",
                  "order=up", "initial=", "cursor=", "cursor=!!", "cursor=e30="]:
        get(query, 400)
    token = get({"initial": "a", "limit": 3})[0]["next_cursor"]
    for change in [{"initial": "A"}, {"initial": "a", "order": "desc"},
                   {"initial": "a", "cursor": token + "x"}, {}]:
        get({"cursor": token, **change}, 400)
    get({"cursor": token, "initial": "a"}, 400, rotate=True)
    metrics["validation"] = True

    for order in ("asc", "desc"):
        for initial in (None, "a", "A", "b", "z"):
            query = {"limit": 7, "order": order}
            if initial:
                query["initial"] = initial
            keys = [i for i in range(1, 124) if not initial or "aAb"[i % 3] == initial]
            keys.sort(key=lambda i: (i * 17 % 7, i), reverse=order == "desc")
            while True:
                page, _ = get(query)
                expected = [{"id": i, "username": "aAb"[i % 3] + str(i)} for i in keys[:7]]
                require(page["items"] == expected, "order or filter")
                keys = keys[7:]
                require(bool(page["next_cursor"]) == bool(keys), "terminal cursor")
                if not keys:
                    break
                query["cursor"] = page["next_cursor"]
    first, _ = get({"limit": 2}, reset=[6, "ties"])
    second, _ = get({"cursor": first["next_cursor"], "limit": 4}, delete=2)
    require([r["id"] for r in second["items"]] == [3, 4, 5, 6]
            and second["next_cursor"] is None, "deleted boundary")
    metrics["traversal"] = True

    for distribution, initial, order in [("ties", None, "asc"), ("ties", "a", "asc"),
                                         ("ties", "a", "desc"), ("unique", None, "asc")]:
        query = {"limit": 2 if order == "asc" else 1, "order": order}
        if initial:
            query["initial"] = initial
        # Obtain a real signed cursor on a sparse table, then restore all rows
        # before timing the same deep seek. No knowledge of cursor encoding.
        dataset = [20000, distribution]
        boundary, _ = get(query, reset=dataset, boundary=order)
        require(boundary["items"][-1]["id"] == (15000 if order == "asc" else 5001)
                and boundary["next_cursor"], "deep boundary")
        page, stats = get(dict(query, limit=1, cursor=boundary["next_cursor"]), reset=dataset)
        key = f"{distribution}_{initial or 'all'}_{order}"
        metrics[key] = stats["steps"]
        require(stats["steps"] < 5000, "deep seek")
        require([item["id"] for item in page["items"]] ==
                ([15001] if order == "asc" else [5000]), "deep result")


def score(source, image=None):
    name = "cf002-" + uuid.uuid4().hex
    command = [sys.executable, "/app/bridge.py"]
    if image:
        command = ["docker", "run", "--rm", "-i", "--name", name, "--network=none",
                   "--user=10001:10001", "--cap-drop=ALL", "--security-opt=no-new-privileges",
                   "--pids-limit=64", "--memory=512m", "--memory-swap=512m", "--cpus=1",
                   "--read-only", "--tmpfs=/tmp:rw,noexec,nosuid,nodev,size=32m",
                   "--log-driver=none", image, "python", "bridge.py"]
    metrics = {}
    ready = False
    proc = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, text=True, encoding="utf-8")
    expired = threading.Event()

    def timeout():
        expired.set()
        proc.kill()

    timer = threading.Timer(80, timeout)
    timer.start()
    try:
        if proc.stdout.readline(128).strip() != '"ready"':
            return dict(reward=None, log="bridge startup failed")
        ready = True
        proc.stdin.write(json.dumps(source) + "\n")
        proc.stdin.flush()
        contract(proc, metrics)
        return dict(reward=1, log="passed", metrics=metrics)
    except AssertionError as exc:
        return dict(reward=0, log="timeout" if expired.is_set() else str(exc), metrics=metrics)
    except (ValueError, TypeError, LookupError, AttributeError, OSError, RecursionError):
        return dict(reward=0 if ready else None,
                    log="timeout" if expired.is_set() else "invalid response", metrics=metrics)
    finally:
        timer.cancel()
        with suppress(BrokenPipeError, OSError):
            proc.stdin.close()
        proc.stdout.close()
        try:
            proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        if image and proc.returncode:
            subprocess.run(["docker", "rm", "-f", name], capture_output=True, timeout=15)


if __name__ == "__main__":
    if sys.argv[1:] != ["--installed"]:
        sys.exit("Use codeforge.py validate cf-002")
    result = score(None)
    print(result)
    if result["reward"] is None:
        sys.exit(2)
    Path("/logs/verifier/reward.txt").write_text(str(result["reward"]))
