from __future__ import annotations

from fastapi import APIRouter, Response
from core.health import dependency_status

router = APIRouter(tags=["health"])


@router.get("/health")
async def health_check():
    status = await dependency_status.check_all()
    return {
        "status": status["status"],
        "service": "company-chatbot",
        "version": "0.1.0",
        "uptime_seconds": status["uptime_seconds"],
        "dependencies": status["dependencies"],
    }


@router.get("/ready")
async def readiness():
    status = await dependency_status.readiness()
    if status["ready"]:
        return {"status": "ready", "uptime_seconds": status["uptime_seconds"]}
    return Response(
        content='{"status":"not_ready","uptime_seconds":' + str(status["uptime_seconds"]) + '}',
        status_code=503,
        media_type="application/json",
    )


@router.get("/live")
async def liveness():
    status = await dependency_status.liveness()
    return {"status": "alive", "uptime_seconds": status["uptime_seconds"]}
