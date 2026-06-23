from __future__ import annotations

import logging
import time
from contextlib import contextmanager
from typing import Any

from core.config import settings

logger = logging.getLogger(__name__)

_tracer = None


def get_tracer():
    global _tracer
    if _tracer is None:
        try:
            from opentelemetry import trace
            from opentelemetry.sdk.trace import TracerProvider
            from opentelemetry.sdk.trace.export import ConsoleSpanExporter, SimpleSpanProcessor

            provider = TracerProvider()
            processor = SimpleSpanProcessor(ConsoleSpanExporter())
            provider.add_span_processor(processor)
            trace.set_tracer_provider(provider)
            _tracer = trace.get_tracer(settings.otel_service_name)
        except Exception as e:
            logger.warning(f"OpenTelemetry setup failed: {e}")
            _tracer = _DummyTracer()
    return _tracer


class _DummyTracer:
    def start_as_current_span(self, name: str):
        return _DummySpan()


class _DummySpan:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def set_attribute(self, key: str, value: Any):
        pass

    def set_status(self, status):
        pass


@contextmanager
def trace_span(name: str, attributes: dict[str, Any] | None = None):
    tracer = get_tracer()
    with tracer.start_as_current_span(name) as span:
        if attributes:
            for k, v in attributes.items():
                span.set_attribute(k, str(v))
        start = time.time()
        try:
            yield span
        except Exception as e:
            span.set_status({"status_code": "ERROR", "description": str(e)})
            raise
        finally:
            elapsed = time.time() - start
            span.set_attribute("duration_ms", round(elapsed * 1000, 2))


class TracingMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        path = scope.get("path", "unknown")
        method = scope.get("method", "GET")

        with trace_span(f"{method} {path}", {"http.method": method, "http.path": path}):
            return await self.app(scope, receive, send)
