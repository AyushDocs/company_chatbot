from __future__ import annotations

import time
from collections import defaultdict

from fastapi import HTTPException, Request, status


class RateLimiter:
    def __init__(self, max_requests: int = 60, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._buckets: dict[str, list[float]] = defaultdict(list)

    async def check(self, request: Request) -> None:
        user_id = getattr(request.state, "auth", None)
        if user_id is None:
            return

        key = user_id.user_id if hasattr(user_id, "user_id") else "anonymous"
        now = time.time()
        window_start = now - self.window_seconds

        bucket = self._buckets[key]
        bucket[:] = [t for t in bucket if t > window_start]

        if len(bucket) >= self.max_requests:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded",
            )
        bucket.append(now)


rate_limiter = RateLimiter()
