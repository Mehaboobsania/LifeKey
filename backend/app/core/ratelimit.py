"""Simple in-memory sliding-window rate limiter.

Sufficient for a local demonstration. Production deployments should use a shared
store (e.g. Redis) — see README security notes.
"""
from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status


class RateLimiter:
    def __init__(self, max_per_minute: int):
        self.max_per_minute = max_per_minute
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str) -> None:
        now = time.monotonic()
        window_start = now - 60.0
        with self._lock:
            dq = self._hits[key]
            while dq and dq[0] < window_start:
                dq.popleft()
            if len(dq) >= self.max_per_minute:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many requests. Please slow down.",
                )
            dq.append(now)


def client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for")
    if fwd:
        return fwd.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


class RedisRateLimiter:
    """Shared sliding-window rate limiter backed by Redis (production multi-instance).

    Gracefully falls back to an in-memory limiter if Redis is unavailable.
    """

    def __init__(self, max_per_minute: int, redis_url: str, prefix: str = "lifekey:rl"):
        self.max_per_minute = max_per_minute
        self.prefix = prefix
        self._fallback = RateLimiter(max_per_minute)
        self._redis = None
        try:
            import redis  # type: ignore

            self._redis = redis.Redis.from_url(redis_url, socket_timeout=1.0, socket_connect_timeout=1.0)
            self._redis.ping()
        except Exception:
            self._redis = None  # honest fallback; no crash

    def check(self, key: str) -> None:
        if self._redis is None:
            self._fallback.check(key)
            return
        try:
            now = time.time()
            window_start = now - 60.0
            k = f"{self.prefix}:{key}"
            pipe = self._redis.pipeline()
            pipe.zremrangebyscore(k, 0, window_start)
            pipe.zcard(k)
            pipe.zadd(k, {str(now): now})
            pipe.expire(k, 60)
            _, count, _, _ = pipe.execute()
            if int(count) >= self.max_per_minute:
                raise HTTPException(status_code=429, detail="Too many requests. Please slow down.")
        except HTTPException:
            raise
        except Exception:
            self._fallback.check(key)  # redis error -> don't break requests
