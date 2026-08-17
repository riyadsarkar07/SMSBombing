import threading
import time
from collections import deque


class RateLimiter:
    def __init__(self, limit, window_seconds):
        self.limit = limit
        self.window_seconds = window_seconds
        self._hits = {}
        self._lock = threading.Lock()
        self._last_prune = time.monotonic()

    def allow(self, key):
        now = time.monotonic()
        with self._lock:
            self._prune(now)
            bucket = self._hits.setdefault(key, deque())
            while bucket and now - bucket[0] >= self.window_seconds:
                bucket.popleft()
            if len(bucket) >= self.limit:
                return False
            bucket.append(now)
            return True

    def _prune(self, now):
        if now - self._last_prune < 60:
            return
        self._last_prune = now
        cutoff = now - self.window_seconds * 2
        stale = [key for key, bucket in self._hits.items() if not bucket or bucket[-1] < cutoff]
        for key in stale:
            del self._hits[key]
