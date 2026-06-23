from __future__ import annotations

import time
import logging

from fastapi import Request

logger = logging.getLogger("company_chatbot.request")


async def log_request(request: Request, response_status: int, duration_ms: float) -> None:
    auth = getattr(request.state, "auth", None)
    user_id = auth.user_id if auth else "anonymous"
    logger.info(
        "request",
        extra={
            "user_id": user_id,
            "method": request.method,
            "path": request.url.path,
            "status": response_status,
            "duration_ms": round(duration_ms, 2),
        },
    )
