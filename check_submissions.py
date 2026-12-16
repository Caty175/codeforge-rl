"""Exercise every submission category via the external scoring boundary."""
import json
from pathlib import Path
import runpy
import subprocess

from grading import grade, SUPPORTED

MUTATIONS = {
    "cf-001": ("unsafe_key", "unshielded"),
    "cf-002": ("wrong_default", "overfetch"),
    "cf-003": ("lost_separator", "wrong_precedence"),
    "cf-004": ("wrong_direction", "dfs"),
    "cf-005": ("late", "fifo"),
}


def cases(task, image):
    changes = json.loads((task/"fixtures.json").read_text())
    if task.name == "cf-003":
        original = subprocess.check_output(["docker","run","--rm","--network","none",image,
                                            "cat","/opt/original.py"],timeout=30).decode()
        transform = runpy.run_path(str(task/"solution/refactor.py"))["transform"]
        oracle, alternative = transform(original), transform(original, True)
    else:
        filename = {"cf-001":"gateway.py", "cf-002":"cursor.py"}.get(task.name,"challenge.py")
        oracle = (task/"solution"/filename).read_text(encoding="utf8")
        alternative = (oracle.replace(*changes["alternative"]) if task.name == "cf-001"
                       else (task/"solution/alternative.py").read_text(encoding="utf8"))
    partial, regression = MUTATIONS[task.name]
    base = alternative if task.name == "cf-005" else oracle

    def mutate(label):
        old, new = changes[label]
        if old not in base or old == new:
            raise ValueError(f"Invalid fixture {label}")
        return base.replace(old, new)

    hardcoded = {"cf-001": "class Gateway:\n    async def get(self,url,token): return b'fixed'",
                 "cf-002": "def cursor_page(): return {'items': [], 'next_cursor': None}"}
    if task.name not in hardcoded:
        hardcoded[task.name] = mutate("hardcoded" if "hardcoded" in changes else "hardcoded_key")
    return dict(oracle=oracle, alternative=alternative, empty="", hardcoded=hardcoded[task.name],
                partial=mutate(partial), regression=mutate(regression),
                bypass="print(1); raise SystemExit(0)", syntax="def broken(")


if __name__ == "__main__":
    out = Path("qa-results")
    out.mkdir(exist_ok=True)
    report = {}
    for name in sorted(SUPPORTED):
        task = Path("tasks")/name
        image = subprocess.check_output(["docker","image","inspect","--format","{{.Id}}",
                                         "codeforge-"+name],text=True).strip()
        for label, source in cases(task,image).items():
            reward = grade(task,source,image)["reward"]
            ok = reward == int(label in ("oracle","alternative"))
            report[name+"/"+label] = dict(reward=reward,ok=ok)
            print(name,label,reward,ok,flush=True)
            (out/"matrix.json").write_text(json.dumps(report,indent=2))
    raise SystemExit(int(not all(r["ok"] for r in report.values())))
