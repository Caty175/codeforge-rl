"""Host-owned submission scoring. Only public operation adapters enter Docker."""
import ast
import json
import re
import runpy
import secrets
import subprocess
import uuid

from task_config import load_task

SUPPORTED = {f"cf-{n:03}" for n in range(1, 6)}


def shared_boundaries(source):
    tree = ast.parse(source)
    functions = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    public = ("set_key", "unset_key", "load_dotenv", "dotenv_values")
    if not all(name in functions for name in public):
        return False
    ignored = {n for f in ast.walk(tree) if isinstance(f, ast.FunctionDef)
               and f.name in ("parse", "get_key") for n in ast.walk(f)}
    nodes = set(ast.walk(tree)) - ignored
    direct = {n for name in public for n in ast.walk(functions[name])}
    for name in ("rewrite", "parse_stream", "with_warn_for_invalid_lines", "find_dotenv", "DotEnv"):
        sites = [n for n in nodes if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
                 and n.func.id == name]
        if len(sites) != 1 or sites[0] in direct:
            return False
    return sum(isinstance(n, ast.Compare) and any(isinstance(a, ast.Attribute) and a.attr == "key"
               for a in ast.walk(n)) for n in nodes) <= 1


def observe(task, image, source, inputs):
    name = "cf-probe-" + uuid.uuid4().hex
    bridge = (task / "tests/observe.py").read_text(encoding="utf8")
    command = ["docker", "run", "--rm", "-i", "--name", name, "--network", "none",
               "--read-only", "--user", "10001:10001", "--cap-drop", "ALL",
               "--security-opt", "no-new-privileges", "--pids-limit", "32", "--cpus", "1",
               "--memory", "512m", "--memory-swap", "512m", "--log-driver", "none",
               "--tmpfs", "/tmp:rw,noexec,nosuid,size=16m", image, "python", "-IB", "-c", bridge]
    # Bound output before it reaches the host. The outer process never imports the submission.
    command[-1] = """import subprocess,sys
p=subprocess.Popen([sys.executable,'-IB','-c',sys.argv[1]],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
data=p.stdout.read(65537)
if len(data)>65536:
    p.kill()
    sys.exit(1)
if p.wait():
    sys.exit(1)
sys.stdout.buffer.write(data)
"""
    try:
        result = subprocess.run([*command, bridge], input=json.dumps([source, inputs]).encode(),
                                capture_output=True, timeout=35)
    except subprocess.TimeoutExpired:
        subprocess.run(["docker", "rm", "-f", name], capture_output=True, timeout=15)
        return None
    if result.returncode in (125, 126, 127):
        raise RuntimeError("Docker could not start observation container")
    if result.returncode:
        return None
    try:
        return json.loads(result.stdout)
    except (ValueError, RecursionError):
        return None


def grade(task, source, image=None):
    load_task(task)
    if task.name not in SUPPORTED:
        raise ValueError("No external scorer registered")
    if not source or not source.strip() or len(source.encode()) > 65536:
        return {"reward": 0}
    try:
        if task.name == "cf-003" and not shared_boundaries(source):
            return {"reward": 0}
    except (SyntaxError, ValueError, RecursionError):
        return {"reward": 0}
    if not image:
        image = subprocess.check_output(["docker", "build", "-q", str(task/"environment")],
                                        timeout=600).decode().strip()
        if not re.fullmatch(r"sha256:[0-9a-f]{64}", image):
            raise RuntimeError("No immutable Docker image ID returned")
    if task.name in ("cf-002", "cf-004", "cf-005"):
        score = runpy.run_path(str(task/"tests/check.py"))["score"]
        return score(source, image) if task.name == "cf-002" else score(image, source)
    a, b, c = ["K" + secrets.token_hex(9) for _ in range(3)]
    if task.name == "cf-001":
        url = "https://example.test/" + c
        inputs = [url, a, b]
        first, second, other = [f"{u} Bearer {t}" for u, t in [(url,a),(url,b),(url+"2",a)]]
        expected = [sorted([first, second, other]), ["CancelledError", first, second, other],
                    first, "HTTPStatusError", "ConnectError", first, 7]
    else:
        inputs = [a,b,c]
        expected = observe(task, image, None, inputs)
        if not isinstance(expected, list) or not expected:
            raise RuntimeError("Baseline probe failed")
    actual = observe(task, image, source, inputs)
    return {"reward": int(actual == expected)}
