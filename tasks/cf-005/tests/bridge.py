from concurrent.futures import ThreadPoolExecutor
import json
import sys
from threading import Barrier, Event, Lock


def race(Cache):
    # Pause one write inside its clock read. A second write at a later
    # time must not leave the cache empty under either serial ordering.
    entered, release = Event(), Event()
    guard = Lock()
    now = 0

    def clock():
        with guard:
            stamp = now
            first = armed and not entered.is_set()
            if first:
                entered.set()
        if first:
            release.wait(2)
        return stamp

    armed = False
    cache = Cache(2, clock)
    armed = True
    with ThreadPoolExecutor(2) as pool:
        a = pool.submit(cache.put, "x", "early", 1)
        if not entered.wait(2):
            raise RuntimeError("clock")
        now = 2
        b = pool.submit(cache.put, "x", "late", 10)
        try:
            b.result(timeout=0.15)
        except TimeoutError:
            pass
        finally:
            release.set()
        a.result()
        b.result()
    return cache.get("x")


def threaded(Cache):
    cache = Cache(8, lambda: 1)
    gate = Barrier(8, timeout=4)

    def worker(key):
        gate.wait()
        for i in range(100):
            cache.put(key, i, 2)
            if cache.get(key) != i:
                return False
            cache.invalidate(key)
        cache.put(key, key, 1)
        return True

    with ThreadPoolExecutor(8) as pool:
        return [list(pool.map(worker, range(8))), [cache.get(i) for i in range(8)]]


def run(Cache, request):
    size, ops = request
    if size == "race":
        return race(Cache)
    if size == "threads":
        return threaded(Cache)
    if size == "subclass":
        size = type("Size", (int,), {})(3)
    now = 0
    try:
        cache = Cache(size, lambda: now)
    except ValueError:
        return "ValueError"
    if ops == "identity":
        value, missing = object(), object()
        key = frozenset([1, 2])
        cache.put(key, value, 3)
        other = Cache(size, lambda: now)
        return [cache.get(key) is value, other.get(key, missing) is missing]
    results = []
    for now, method, key, *args in ops:
        if isinstance(key, list):
            key = tuple(key)
        results.append(getattr(cache, method)(key, *args))
    return results


if __name__ == "__main__":
    output = sys.stdout
    sys.stdout = sys.stderr
    print("ready", file=output, flush=True)
    source = json.loads(sys.stdin.readline())
    if source is None:
        from challenge import Cache
    else:
        import types
        module = types.ModuleType("challenge")
        sys.modules["challenge"] = module
        module.__file__ = "/app/challenge.py"
        exec(compile(source, module.__file__, "exec"), vars(module))
        Cache = module.Cache
    for line in sys.stdin:
        try:
            response = run(Cache, json.loads(line))
            print(json.dumps(response, allow_nan=False), file=output, flush=True)
        except Exception:
            print('"exception"', file=output, flush=True)
