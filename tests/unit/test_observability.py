from __future__ import annotations

import pytest
from monitoring.tracing import trace_span, _DummyTracer, _DummySpan
from monitoring.metrics import MetricsCollector, metrics
from evaluation.feedback_loop import feedback_loop


class TestTracing:
    def test_trace_span_basic(self):
        with trace_span("test-span") as span:
            assert span is not None

    def test_trace_span_with_attributes(self):
        with trace_span("test-span", {"key": "value"}) as span:
            assert span is not None

    def test_trace_span_exception(self):
        with pytest.raises(ValueError):
            with trace_span("test-span"):
                raise ValueError("test error")

    def test_dummy_tracer(self):
        tracer = _DummyTracer()
        with tracer.start_as_current_span("test") as span:
            assert isinstance(span, _DummySpan)

    def test_dummy_span_attributes(self):
        span = _DummySpan()
        span.set_attribute("key", "value")
        span.set_status({"status_code": "OK"})


class TestMetrics:
    def test_record_request(self):
        collector = MetricsCollector()
        collector.record_request("GET", "/health", 200, 0.1)

    def test_record_chat(self):
        collector = MetricsCollector()
        collector.record_chat(stream=True, latency=1.5)

    def test_record_retrieval(self):
        collector = MetricsCollector()
        collector.record_retrieval(0.5)

    def test_record_rerank(self):
        collector = MetricsCollector()
        collector.record_rerank(0.2)

    def test_record_security_check(self):
        collector = MetricsCollector()
        collector.record_security_check("pass")
        collector.record_security_check("blocked")

    def test_record_jailbreak(self):
        collector = MetricsCollector()
        collector.record_jailbreak("dan")
        collector.record_jailbreak("prompt_leak")

    def test_record_cache_hit_miss(self):
        collector = MetricsCollector()
        collector.record_cache_hit("kv")
        collector.record_cache_miss("kv")

    def test_record_cost(self):
        collector = MetricsCollector()
        collector.record_cost("gpt-4o", "user1", 0.05)

    def test_record_chunks(self):
        collector = MetricsCollector()
        collector.record_chunks("index", 100)

    def test_record_feedback(self):
        collector = MetricsCollector()
        collector.record_feedback(5)
        collector.record_feedback(1)

    def test_record_blockchain_log(self):
        collector = MetricsCollector()
        collector.record_blockchain_log("success")

    def test_set_active_sessions(self):
        collector = MetricsCollector()
        collector.set_active_sessions(42)


class TestFeedbackMetrics:
    def test_feedback_recorded(self):
        stats = feedback_loop.get_feedback_stats()
        initial_total = stats["total"]

        feedback_loop.record_feedback("test", "q", "a", 5, ["c1"])
        new_stats = feedback_loop.get_feedback_stats()
        assert new_stats["total"] == initial_total + 1
