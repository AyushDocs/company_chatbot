from __future__ import annotations

import asyncio
import logging
import time
from contextlib import asynccontextmanager
from typing import AsyncGenerator, Any

from core.circuit_breaker import openai_circuit, qdrant_circuit, redis_circuit, blockchain_circuit

logger = logging.getLogger(__name__)


class DependencyStatus:
    def __init__(self) -> None:
        self._start_time = time.time()
        self._ready = False

    def mark_ready(self) -> None:
        self._ready = True

    @property
    def uptime_seconds(self) -> float:
        return time.time() - self._start_time

    async def check_openai(self) -> dict[str, Any]:
        status = openai_circuit.get_status()
        return {
            "name": "openai",
            "state": status["state"],
            "healthy": status["state"] != "open",
        }

    async def check_qdrant(self) -> dict[str, Any]:
        status = qdrant_circuit.get_status()
        return {
            "name": "qdrant",
            "state": status["state"],
            "healthy": status["state"] != "open",
        }

    async def check_redis(self) -> dict[str, Any]:
        status = redis_circuit.get_status()
        return {
            "name": "redis",
            "state": status["state"],
            "healthy": status["state"] != "open",
        }

    async def check_blockchain(self) -> dict[str, Any]:
        status = blockchain_circuit.get_status()
        return {
            "name": "blockchain",
            "state": status["state"],
            "healthy": status["state"] != "open",
        }

    async def check_all(self) -> dict[str, Any]:
        checks = await asyncio.gather(
            self.check_openai(),
            self.check_qdrant(),
            self.check_redis(),
            self.check_blockchain(),
        )
        deps = {c["name"]: {"state": c["state"], "healthy": c["healthy"]} for c in checks}
        all_healthy = all(c["healthy"] for c in checks)
        return {
            "status": "healthy" if all_healthy else "degraded",
            "uptime_seconds": self.uptime_seconds,
            "ready": self._ready,
            "dependencies": deps,
        }

    async def readiness(self) -> dict[str, Any]:
        result = await self.check_all()
        return {
            "ready": self._ready and result["status"] == "healthy",
            "uptime_seconds": self.uptime_seconds,
            "dependencies": result["dependencies"],
        }

    async def liveness(self) -> dict[str, Any]:
        return {
            "alive": True,
            "uptime_seconds": self.uptime_seconds,
        }


dependency_status = DependencyStatus()
