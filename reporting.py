"""Read completed CodeForge trials and render or remove selected runs."""
import csv
import io
import json
import re
import shutil
from math import comb
from statistics import mean

from task_config import TASK_ID

COLUMNS = ("job", "benchmark", "task", "category", "agent", "model", "status", "reward",
           "duration_sec", "agent_sec", "cpu_sec", "cpu_pct", "peak_bytes",
           "api_calls", "input_tokens", "output_tokens", "cost_usd", "error")


def completed(root, task=None, benchmark=None):
    jobs = root / "jobs"
    if jobs.is_symlink() or jobs.is_junction():
        raise ValueError("Refusing linked jobs directory")
    for folder in sorted(jobs.glob("cf-*")):
        if not re.fullmatch(TASK_ID + r"-[a-f0-9]{12}", folder.name):
            continue
        if folder.is_symlink() or folder.is_junction() or not folder.is_dir():
            continue
        path = folder / "summary.json"
        if not path.is_file() or path.is_symlink():
            continue
        name = folder.name.rsplit("-", 1)[0]
        if task is not None and name != task:
            continue
        data = json.loads(path.read_text(encoding="utf8"))
        if (not isinstance(data, dict) or data.get("task") != name
                or data.get("status") not in ("passed", "failed", "error")):
            raise ValueError(f"Invalid summary in {folder}")
        if benchmark is not None and data.get("benchmark") != benchmark:
            continue
        yield folder, dict(data, job=folder.name)


def clean(entries, yes):
    for folder, _ in entries:
        if yes:
            if folder.resolve() != folder or folder.is_symlink() or folder.is_junction():
                raise ValueError(f"Unsafe job path {folder}")
            shutil.rmtree(folder)
            print("Removed", folder)
        else:
            print("Would remove", folder)
    if not yes:
        print("Preview only. Use --yes to delete listed jobs.")


def totals(rows, k=3):
    counts = {s: sum(row["status"] == s for row in rows) for s in ("passed", "failed", "error")}
    graded = counts["passed"] + counts["failed"]
    stats = dict(runs=len(rows), **counts, success_rate=counts["passed"]/graded if graded else None)
    attempts = {}
    for row in rows:
        if row["status"] != "error":
            key = tuple(row.get(f) for f in ("task", "agent", "model"))
            attempts.setdefault(key, []).append(row["status"] == "passed")
    for size in sorted({1, k}):
        scores = [1 - comb(len(a)-sum(a), size)/comb(len(a), size)
                  for a in attempts.values() if len(a) >= size]
        stats[f"pass@{size}"] = mean(scores) if scores else None
        stats[f"eligible@{size}"] = len(scores)
    for field, op in (("duration_sec", sum), ("agent_sec", sum), ("cpu_sec", sum),
                      ("cpu_pct", mean), ("peak_bytes", max), ("api_calls", sum),
                      ("input_tokens", sum), ("output_tokens", sum), ("cost_usd", sum)):
        values = [r[field] for r in rows if r.get(field) is not None]
        stats[field] = op(values) if values else None
        if field == "cost_usd":
            stats["priced_runs"] = len(values)
    return stats


def render(rows, fmt, k=3, summary=False):
    overall = totals(rows, k)
    groups = {}
    for field in ("agent", "model", "category", "task"):
        buckets = {}
        for row in rows:
            key = row.get(field) or "unknown"
            if field == "model" and not row.get(field):
                continue
            buckets.setdefault(key, []).append(row)
        groups[field] = {key: totals(items, k) for key, items in buckets.items()}
    aggregates = [dict(group="All", **overall)]
    for field, buckets in groups.items():
        aggregates.extend(dict(group=f"{field} / {key}", **stats) for key, stats in buckets.items())
    if fmt == "json":
        return json.dumps(dict(overall=overall, groups=groups, runs=rows), indent=2)
    if fmt == "csv":
        stream = io.StringIO()
        fields = tuple(aggregates[0]) if summary else COLUMNS
        writer = csv.DictWriter(stream, fields, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(aggregates if summary else rows)
        return stream.getvalue()

    def table(fields, records):
        def line(values):
            cells = [str(v).replace("|", "\\|").replace("\n", " ") if v is not None else "" for v in values]
            return "| " + " | ".join(cells) + " |"
        return [line(fields), line(["---"] * len(fields)),
                *(line(record.get(k) for k in fields) for record in records)]

    lines = ["# CodeForge evaluations", ""]
    for item in aggregates:
        for key in ("success_rate", "pass@1", f"pass@{k}"):
            rate = item[key]
            if not isinstance(rate, str):
                item[key] = f"{rate:.1%}" if rate is not None else "N/A"
    metrics = list(overall)
    lines.extend(table(("group", *metrics[:metrics.index("duration_sec")]), aggregates))
    lines.extend(["", "## Resources and usage", "",
                  "Totals include available measurements only. CPU percent is averaged and peak memory is the maximum.",
                  "", *table(("group", *metrics[metrics.index("duration_sec"):]), aggregates)])
    lines.extend(["", "## Runs", "", *table(COLUMNS, rows)])
    return "\n".join(lines)
