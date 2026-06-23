from __future__ import annotations

import asyncio
import time
import pytest

from core.circuit_breaker import CircuitBreaker, CircuitBreakerOpenError, CircuitState
from core.retry import retry_with_backoff, async_retryable
from core.health import DependencyStatus


class TestCircuitBreaker:
    @pytest.mark.asyncio
    async def test_closed_on_init(self):
        cb = CircuitBreaker("test", failure_threshold=3)
        assert cb.state == CircuitState.CLOSED

    @pytest.mark.asyncio
    async def test_opens_after_threshold(self):
        cb = CircuitBreaker("test", failure_threshold=3, recovery_timeout=60)

        async def fail():
            raise ValueError("fail")

        for _ in range(3):
            with pytest.raises(ValueError):
                await cb.call(fail)

        assert cb.state == CircuitState.OPEN

    @pytest.mark.asyncio
    async def test_raises_when_open(self):
        cb = CircuitBreaker("test", failure_threshold=1, recovery_timeout=60)

        async def fail():
            raise ValueError("fail")

        with pytest.raises(ValueError):
            await cb.call(fail)

        with pytest.raises(CircuitBreakerOpenError):
            await cb.call(fail)

    @pytest.mark.asyncio
    async def test_half_open_on_timeout(self):
        cb = CircuitBreaker("test", failure_threshold=1, recovery_timeout=0.1)

        async def fail():
            raise ValueError("fail")

        with pytest.raises(ValueError):
            await cb.call(fail)

        assert cb.state == CircuitState.OPEN

        await asyncio.sleep(0.15)

        async def succeed():
            return "ok"

        result = await cb.call(succeed)
        assert result == "ok"
        assert cb.state == CircuitState.CLOSED

    @pytest.mark.asyncio
    async def test_reopens_on_half_open_failure(self):
        cb = CircuitBreaker("test", failure_threshold=1, recovery_timeout=0.1)

        async def fail():
            raise ValueError("fail")

        with pytest.raises(ValueError):
            await cb.call(fail)

        assert cb.state == CircuitState.OPEN

        await asyncio.sleep(0.15)

        with pytest.raises(ValueError):
            await cb.call(fail)

        assert cb.state == CircuitState.OPEN

    @pytest.mark.asyncio
    async def test_reset(self):
        cb = CircuitBreaker("test", failure_threshold=1, recovery_timeout=60)

        async def fail():
            raise ValueError("fail")

        with pytest.raises(ValueError):
            await cb.call(fail)

        assert cb.state == CircuitState.OPEN
        cb.reset()
        assert cb.state == CircuitState.CLOSED
        assert cb._failure_count == 0

    def test_get_status(self):
        cb = CircuitBreaker("test", failure_threshold=5)
        status = cb.get_status()
        assert status["name"] == "test"
        assert status["state"] == "closed"

    @pytest.mark.asyncio
    async def test_concurrent_calls(self):
        cb = CircuitBreaker("test", failure_threshold=3, recovery_timeout=60)

        async def succeed():
            return "ok"

        results = await asyncio.gather(*[cb.call(succeed) for _ in range(5)])
        assert all(r == "ok" for r in results)
        assert cb.state == CircuitState.CLOSED


class TestRetry:
    @pytest.mark.asyncio
    async def test_succeeds_first_try(self):
        async def succeed():
            return "ok"

        result = await retry_with_backoff(succeed, max_retries=3)
        assert result == "ok"

    @pytest.mark.asyncio
    async def test_retries_then_succeeds(self):
        attempt_count = 0

        async def eventually_succeeds():
            nonlocal attempt_count
            attempt_count += 1
            if attempt_count < 3:
                raise ValueError("not yet")
            return "ok"

        result = await retry_with_backoff(eventually_succeeds, max_retries=3)
        assert result == "ok"
        assert attempt_count == 3

    @pytest.mark.asyncio
    async def test_all_retries_fail(self):
        async def always_fails():
            raise ValueError("always")

        with pytest.raises(ValueError):
            await retry_with_backoff(always_fails, max_retries=2)

    @pytest.mark.asyncio
    async def test_retryable_decorator(self):
        attempt_count = 0

        @async_retryable(max_retries=2)
        async def decorated():
            nonlocal attempt_count
            attempt_count += 1
            if attempt_count < 2:
                raise ValueError("not yet")
            return "ok"

        result = await decorated()
        assert result == "ok"
        assert attempt_count == 2


class TestDependencyStatus:
    @pytest.mark.asyncio
    async def test_initial_not_ready(self):
        ds = DependencyStatus()
        result = await ds.readiness()
        assert result["ready"] is False

    @pytest.mark.asyncio
    async def test_mark_ready(self):
        ds = DependencyStatus()
        ds.mark_ready()
        result = await ds.liveness()
        assert result["alive"] is True

    @pytest.mark.asyncio
    async def test_check_all(self):
        ds = DependencyStatus()
        result = await ds.check_all()
        assert "openai" in result["dependencies"]
        assert "qdrant" in result["dependencies"]
        assert "redis" in result["dependencies"]
        assert "blockchain" in result["dependencies"]

    @pytest.mark.asyncio
    async def test_uptime(self):
        ds = DependencyStatus()
        assert ds.uptime_seconds >= 0
