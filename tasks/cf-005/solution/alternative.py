from collections import OrderedDict
from threading import RLock


class Cache:
    def __init__(self, capacity, clock):
        if type(capacity) is not int or capacity < 1:
            raise ValueError("capacity")
        self.capacity = capacity
        self.clock = clock
        self.data = OrderedDict()
        self.lock = RLock()

    def _purge(self, now):
        for key, (_, deadline) in list(self.data.items()):
            if deadline <= now:
                del self.data[key]

    def get(self, key, default=None):
        with self.lock:
            self._purge(self.clock())
            if key not in self.data:
                return default
            self.data.move_to_end(key)
            return self.data[key][0]

    def put(self, key, value, ttl):
        with self.lock:
            now = self.clock()
            self._purge(now)
            self.data.pop(key, None)
            if ttl > 0:
                self.data[key] = (value, now + ttl)
            if len(self.data) > self.capacity:
                self.data.popitem(last=False)

    def invalidate(self, key):
        with self.lock:
            self.data.pop(key, None)
