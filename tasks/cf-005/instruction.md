# Repair the Cachetools TTL adapter

Repair only /app/challenge.py. This is a deliberately faulty adapter in a
Cachetools 5.5.2 checkout. You may use cachetools and the standard library.
Keep the upstream package and its tests unchanged.

* Cache(capacity, clock) accepts only a positive plain int capacity. Reject
  bool, int subclasses and other invalid capacities with ValueError.
* Use the injected monotonic clock in seconds, including fractional times.
  put(key, value, ttl) replaces the entry, resets its lifetime and makes
  it most recently used. A zero or negative ttl removes the key.
* get(key, default=None) returns default on a miss or when now >= deadline.
  On a hit return the original value object and refresh only its recency.
* Reclaim expired entries before evicting the least recently used live key.
  Never exceed the configured live capacity.
* invalidate(key) removes only that key and tolerates misses. Both writes
  return None. Support hashable keys and arbitrary values including None.
* Each public operation on a shared instance must be atomic, including
  expiration checks, replacement and eviction. Instances are independent.
