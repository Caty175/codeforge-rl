from threading import RLock

from cachetools import TLRUCache


def deadline(key, entry, now):
    return now + entry[1]


class Cache:
    def __init__(self, capacity, clock):
        if type(capacity) is not int or capacity < 1:
            raise ValueError("capacity")
        self.data = TLRUCache(capacity, deadline, timer=clock)
        self.lock = RLock()

    def get(self, key, default=None):
        with self.lock:
            entry = self.data.get(key)
            return default if entry is None else entry[0]

    def put(self, key, value, ttl):
        with self.lock:
            if ttl <= 0:
                self.data.pop(key, None)
            else:
                self.data[key] = (value, ttl)

    def invalidate(self, key):
        with self.lock:
            self.data.pop(key, None)
