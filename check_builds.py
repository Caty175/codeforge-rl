"""Compare two uncached builds without relying on image timestamps."""
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
CACHED = "--cached" in sys.argv
OUT = ROOT / "qa-results" / ("cached" if CACHED else "fresh")
PROBE = """
import hashlib,json,importlib.metadata as md,pathlib,sys
files = {str(p):hashlib.sha256(p.read_bytes()).hexdigest()
         for p in sorted(pathlib.Path('/app').rglob('*'))
         if p.is_file() and not {'.git','__pycache__','.pytest_cache'}.intersection(p.parts)}
print(json.dumps(dict(python=sys.version,files=files,packages=sorted(
    (d.name,d.version) for d in md.distributions())),sort_keys=True))
"""


def check(task):
    runs = []
    for index in (1, 2):
        tag = f"codeforge-qa-{task.name}:{index}"
        subprocess.run(["docker","build",*([] if CACHED else ["--no-cache"]),"--progress=plain","-t",tag,str(task/"environment")],
                       timeout=900,check=True)
        output = subprocess.check_output(["docker","run","--rm","--network","none",tag,
                                          "python","-B","-c",PROBE],timeout=120)
        runs.append(json.loads(output))
        (OUT/f"{task.name}-{index}.json").write_bytes(output)
    return runs[0] == runs[1]


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True, parents=True)
    results = {}
    for config in sorted((ROOT/"tasks").glob("*/task.toml")):
        task = config.parent
        if any(arg.startswith('cf-') for arg in sys.argv) and task.name not in sys.argv[1:]:
            continue
        try:
            results[task.name] = check(task)
        except (subprocess.SubprocessError, OSError, ValueError) as exc:
            results[task.name] = str(exc)
        print(task.name, results[task.name], flush=True)
        (OUT/"builds.json").write_text(json.dumps(results, indent=2))
    sys.exit(int(not results or any(v is not True for v in results.values())))
