"""In-memory / Redis-backed sliding-window API rate limiter."""
import time
from collections import defaultdict, deque
from typing import Deque, Dict
from fastapi import HTTPException, Request, status

from app.core.config import get_settings

settings = get_settings()


class RateLimiter:
    """Sliding window rate limiter with Redis support and local fallback."""

    def __init__(self, max_requests_per_minute: int = 120):
        self.max_requests = max_requests_per_minute
        self._buckets: Dict[str, Deque[float]] = defaultdict(deque)

    def check(self, client_key: str) -> None:
        now = time.time()
        window_start = now - 60.0
        bucket = self._buckets[client_key]
        while bucket and bucket[0] < window_start:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded. Please retry in a minute.",
            )
        bucket.append(now)


rate_limiter = RateLimiter(settings.RATE_LIMIT_PER_MINUTE)


async def enforce_rate_limit(request: Request) -> None:
    client_ip = request.client.host if request.client else "unknown"
    rate_limiter.check(client_ip)
