"""Shared CodeForge task schema and scaffold."""
import math
from pathlib import Path
import re
import shutil
import tomllib

DEFAULTS = dict(max_tokens=4096, max_output_tokens=122880)
TASK_ID = r"cf-[0-9]{3,}"


def project_root():
    """Use the source checkout, or locate it from an installed CLI."""
    source = Path(__file__).resolve().parent
    cwd = Path.cwd().resolve()
    for root in (source, cwd, *cwd.parents):
        if (root / "tasks").is_dir() and (root / "templates/python/task.toml").is_file():
            return root
    return cwd


def load_task(task):
    def require(ok, field):
        if not ok:
            raise ValueError(f"{task.name}: invalid or missing {field}")

    with (task / "task.toml").open("rb") as stream:
        config = tomllib.load(stream)
    require(config.get("schema_version") == "1.4", "schema_version")
    for section in ("metadata", "environment", "agent", "verifier"):
        require(isinstance(config.get(section), dict), section)
    meta = config["metadata"]
    require(meta.get("id") == task.name and re.fullmatch(TASK_ID, task.name), "metadata.id")
    fields = "title description category difficulty language author version module"
    if meta.get("origin") != "synthetic":
        fields += " repository commit license attribution"
    for field in fields.split():
        require(isinstance(meta.get(field), str) and meta[field].strip(), "metadata." + field)
    if "commit" in meta:
        require(isinstance(meta["commit"], str) and re.fullmatch("[0-9a-f]{40}", meta["commit"]), "metadata.commit")
    tags = meta.get("tags")
    require(isinstance(tags, list) and tags and all(isinstance(t, str) and t.strip() for t in tags), "metadata.tags")
    module = meta["module"]
    require(re.fullmatch(r"(?:[\w-]+/)*[\w-]+\.py", module), "metadata.module")
    for section in ("agent", "verifier"):
        value = config[section].get("timeout_sec")
        require(type(value) in (int, float) and math.isfinite(value) and value > 0, section + ".timeout_sec")
    for field in ("cpus", "memory_mb", "storage_mb"):
        value = config["environment"].get(field)
        require(type(value) is int and value > 0, "environment." + field)
    budget = meta.get("budget", {})
    require(isinstance(budget, dict) and budget.keys() <= DEFAULTS.keys(), "metadata.budget")
    for field, value in budget.items():
        require(type(value) is int and value > 0, "metadata.budget." + field)
    meta["budget"] = DEFAULTS | budget
    for name in ("instruction.md", "environment/Dockerfile", "solution/solve.sh", "tests/test.sh"):
        path = task / name
        require(path.is_file() and path.read_text(encoding="utf8").strip(), name)
    return config


def scaffold(root, name):
    if not re.fullmatch(TASK_ID, name):
        raise ValueError("Expected cf- followed by at least three digits")
    task = root / "tasks" / name
    shutil.copytree(root / "templates/python", task)
    config = task / "task.toml"
    config.write_text(config.read_text(encoding="utf8").replace("{{id}}", name), encoding="utf8", newline="\n")
    load_task(task)
    return task
