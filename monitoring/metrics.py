from __future__ import annotations

import time
import threading
from typing import Any

from prometheus_client import Counter, Histogram, Gauge, Summary


REQUEST_COUNT = Counter(
    "chatbot_requests_total",
    "Total number of requests",
    ["method", "endpoint", "status_code"],
)

REQUEST_LATENCY = Histogram(
    "chatbot_request_latency_seconds",
    "Request latency in seconds",
    ["method", "endpoint"],
    buckets=[0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0],
)

CHAT_LATENCY = Histogram(
    "chatbot_chat_latency_seconds",
    "Chat endpoint latency",
    ["stream"],
    buckets=[0.5, 1.0, 2.0, 5.0, 10.0, 30.0],
)

RETRIEVAL_LATENCY = Histogram(
    "chatbot_retrieval_latency_seconds",
    "Retrieval pipeline latency",
    buckets=[0.1, 0.25, 0.5, 1.0, 2.5, 5.0],
)

RERANK_LATENCY = Histogram(
    "chatbot_rerank_latency_seconds",
    "Reranker latency",
    buckets=[0.05, 0.1, 0.25, 0.5, 1.0],
)

SECURITY_CHECKS = Counter(
    "chatbot_security_checks_total",
    "Security checks performed",
    ["result"],
)

JAILBREAK_DETECTIONS = Counter(
    "chatbot_jailbreak_detections_total",
    "Jailbreak detection count",
    ["type"],
)

CACHE_HITS = Counter(
    "chatbot_cache_hits_total",
    "Cache hits",
    ["cache_type"],
)

CACHE_MISSES = Counter(
    "chatbot_cache_misses_total",
    "Cache misses",
    ["cache_type"],
)

ACTIVE_SESSIONS = Gauge(
    "chatbot_active_sessions",
    "Number of active chat sessions",
)

COST_TOTAL = Counter(
    "chatbot_cost_usd_total",
    "Total API cost in USD",
    ["model", "user_id"],
)

CHUNKS_PROCESSED = Counter(
    "chatbot_chunks_processed_total",
    "Total chunks processed",
    ["operation"],
)

FEEDBACK_COUNT = Counter(
    "chatbot_feedback_total",
    "User feedback count",
    ["rating"],
)

BLOCKCHAIN_LOGS = Counter(
    "chatbot_blockchain_logs_total",
    "Blockchain audit log entries",
    ["status"],
)


class MetricsCollector:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._custom_metrics: dict[str, Any] = {}

    def record_request(self, method: str, endpoint: str, status_code: int, latency: float):
        REQUEST_COUNT.labels(method=method, endpoint=endpoint, status_code=status_code).inc()
        REQUEST_LATENCY.labels(method=method, endpoint=endpoint).observe(latency)

    def record_chat(self, stream: bool, latency: float):
        CHAT_LATENCY.labels(stream=str(stream)).observe(latency)

    def record_retrieval(self, latency: float):
        RETRIEVAL_LATENCY.observe(latency)

    def record_rerank(self, latency: float):
        RERANK_LATENCY.observe(latency)

    def record_security_check(self, result: str):
        SECURITY_CHECKS.labels(result=result).inc()

    def record_jailbreak(self, jailbreak_type: str):
        JAILBREAK_DETECTIONS.labels(type=jailbreak_type).inc()

    def record_cache_hit(self, cache_type: str):
        CACHE_HITS.labels(cache_type=cache_type).inc()

    def record_cache_miss(self, cache_type: str):
        CACHE_MISSES.labels(cache_type=cache_type).inc()

    def record_cost(self, model: str, user_id: str, amount: float):
        COST_TOTAL.labels(model=model, user_id=user_id).inc(amount)

    def record_chunks(self, operation: str, count: int):
        CHUNKS_PROCESSED.labels(operation=operation).inc(count)

    def record_feedback(self, rating: int):
        FEEDBACK_COUNT.labels(str(rating)).inc()

    def record_blockchain_log(self, status: str):
        BLOCKCHAIN_LOGS.labels(status=status).inc()

    def set_active_sessions(self, count: int):
        ACTIVE_SESSIONS.set(count)


metrics = MetricsCollector()
