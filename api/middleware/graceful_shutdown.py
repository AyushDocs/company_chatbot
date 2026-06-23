from __future__ import annotations

import logging
import signal
import time
from typing import Any, Set

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

logger = logging.getLogger(__name__)


class GracefulShutdownMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, shutdown_timeout: int = 30):
        super().__init__(app)
        self.shutdown_timeout = shutdown_timeout
        self._shutting_down = False
        self._in_flight: Set[str] = set()

    async def dispatch(self, request: Request, call_next):
        if self._shutting_down:
            return JSONResponse(
                status_code=503,
                content={"error": "Server is shutting down, please retry later"},
            )

        request_id = id(request)
        self._in_flight.add(request_id)
        try:
            response = await call_next(request)
            return response
        finally:
            self._in_flight.discard(request_id)

    async def shutdown(self) -> None:
        self._shutting_down = True
        logger.info(f"Waiting for {len(self._in_flight)} in-flight requests to complete...")
        start = time.time()
        while self._in_flight:
            if time.time() - start > self.shutdown_timeout:
                logger.warning(f"Shutdown timeout reached, {len(self._in_flight)} requests still in flight")
                break
            await asyncio.sleep(0.1)
        logger.info("Graceful shutdown complete")


import asyncio
