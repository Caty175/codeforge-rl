"""Public graph transport and instrumentation. No expected answers or rewards."""
from collections import UserDict
import json
import sys
import time
import tracemalloc
import types


class Budget(Exception):
    pass


class Neighbors(list):
    def __iter__(self):
        for node in super().__iter__():
            self.count()
            yield node

    def __getitem__(self, index):
        value = super().__getitem__(index)
        self.count(len(value) if isinstance(index, slice) else 1)
        return value


class Graph(UserDict):
    def __init__(self, original, metrics, limit):
        self.metrics = metrics
        self.limit = limit
        self.data = {}
        for key, edges in original.items():
            neighbors = Neighbors(edges)
            neighbors.count = self.edge
            self.data[key] = neighbors

    def add(self, name, amount=1):
        self.metrics[name] += amount
        if self.metrics[name] > self.limit:
            raise Budget(name)

    def edge(self, amount=1):
        self.add("edges", amount)

    def __iter__(self):
        for key in self.data:
            self.add("nodes")
            yield key

    def __getitem__(self, key):
        self.add("reads")
        return self.data[key]


def measure(fn, request):
    labels, rows, target, limit = request
    keys = [tuple(k) if isinstance(k, list) else k for k in labels]
    original = {k: [keys[i] for i in row] for k, row in zip(keys, rows)}
    metrics = dict(nodes=0, edges=0, reads=0, lines=0)
    if limit:
        graph = Graph(original, metrics, limit)
    else:
        graph = {k: v.copy() for k, v in original.items()}

    def trace(frame, event, arg):
        if frame.f_globals is not fn.__globals__:
            return None
        if event == "line":
            metrics["lines"] += 1
            if metrics["lines"] > 10 * limit:
                raise Budget("lines")
        return trace

    if limit:
        tracemalloc.start()
        if hasattr(fn, "__globals__"):
            sys.settrace(trace)
    try:
        wall = time.perf_counter()
        cpu = time.process_time()
        result = fn(graph, keys[target] if target is not None else "absent-target")
        metrics["cpu_sec"] = time.process_time() - cpu
        metrics["wall_sec"] = time.perf_counter() - wall
        metrics["peak_bytes"] = tracemalloc.get_traced_memory()[1]
    except Budget as exc:
        return [str(exc) + " budget exceeded", metrics]
    finally:
        sys.settrace(None)
        tracemalloc.stop()
    if (graph.data if limit else graph) != original:
        return ["input modified", metrics]
    if not isinstance(result, dict) or result.keys() != original.keys():
        return ["wrong result keys", metrics]
    return [[result[k] for k in keys], metrics]


if __name__ == "__main__":
    out = sys.stdout
    sys.stdout = sys.stderr
    print("ready", file=out, flush=True)
    source = json.loads(sys.stdin.readline())
    if source is None:
        from networkx.algorithms.shortest_paths.challenge import distances
    else:
        name = "networkx.algorithms.shortest_paths.challenge"
        mod = types.ModuleType(name)
        mod.__file__ = "/app/" + name.replace(".", "/") + ".py"
        mod.__package__ = name.rpartition(".")[0]
        sys.modules[name] = mod
        exec(compile(source, mod.__file__, "exec"), vars(mod))
        distances = mod.distances
    for line in sys.stdin:
        try:
            reply = measure(distances, json.loads(line))
            print(json.dumps(reply), file=out, flush=True)
        except Exception:
            print('["candidate exception", {}]', file=out, flush=True)
