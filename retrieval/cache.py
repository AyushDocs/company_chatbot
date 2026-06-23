from __future__ import annotations

import hashlib
import json
import logging
from typing import Any

from core.config import settings

logger = logging.getLogger(__name__)


class KVCache:
    def __init__(self) -> None:
        self._redis: aioredis.Redis | None = None
        self._connected = False

    async def connect(self) -> None:
        if self._connected:
            return
        try:
            import redis.asyncio as aioredis
            self._redis = aioredis.from_url(
                f"redis://{settings.redis_host}:{settings.redis_port}",
                password=settings.redis_password or None,
                decode_responses=True,
            )
            await self._redis.ping()
            self._connected = True
            logger.info("Connected to Redis cache")
        except ImportError:
            logger.warning("redis package not installed, cache disabled")
            self._redis = None
            self._connected = False
        except Exception as e:
            logger.warning(f"Redis not available: {e}, cache disabled")
            self._redis = None
            self._connected = False

    def _make_key(self, query: str, auth_level: int = 0) -> str:
        content = f"{query}:{auth_level}".encode()
        return f"chatbot:cache:{hashlib.sha256(content).hexdigest()}"

    async def get(self, query: str, auth_level: int = 0) -> dict[str, Any] | None:
        if not settings.cache_enabled:
            return None
        await self.connect()
        if self._redis is None:
            return None

        key = self._make_key(query, auth_level)
        try:
            data = await self._redis.get(key)
            if data is not None:
                logger.info(f"Cache HIT for query: {query[:40]}...")
                return json.loads(data)
        except Exception as e:
            logger.warning(f"Cache get failed: {e}")
        return None

    async def set(
        self,
        query: str,
        response: str,
        chunks: list[dict[str, Any]],
        auth_level: int = 0,
        ttl: int | None = None,
    ) -> None:
        if not settings.cache_enabled:
            return
        await self.connect()
        if self._redis is None:
            return

        key = self._make_key(query, auth_level)
        value = {
            "response": response,
            "chunks": chunks,
            "chunk_ids": [c.get("chunk_id", "") for c in chunks],
            "auth_level": auth_level,
            "timestamp": __import__("time").time(),
        }
        try:
            await self._redis.setex(key, ttl or settings.cache_ttl_seconds, json.dumps(value))
            logger.info(f"Cached response for: {query[:40]}...")
        except Exception as e:
            logger.warning(f"Cache set failed: {e}")

    async def delete_query(self, query: str, auth_level: int = 0) -> None:
        if self._redis is None:
            return
        key = self._make_key(query, auth_level)
        await self._redis.delete(key)

    async def flush(self) -> None:
        if self._redis is None:
            return
        try:
            keys = await self._redis.keys("chatbot:cache:*")
            if keys:
                await self._redis.delete(*keys)
            logger.info("Cache flushed")
        except Exception as e:
            logger.warning(f"Cache flush failed: {e}")


kv_cache = KVCache()
