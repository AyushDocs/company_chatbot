from __future__ import annotations

import logging
import time
from collections import defaultdict
from typing import Any

import numpy as np
from sklearn.metrics.pairwise import cosine_similarity

from auth.behavioral_fingerprint import fingerprint_store
from auth.models import AuthContext

logger = logging.getLogger(__name__)


class BehavioralAnalyzer:
    def __init__(self) -> None:
        self._query_history: dict[str, list[dict[str, Any]]] = defaultdict(list)
        self._session_scores: dict[str, float] = defaultdict(float)
        self._global_threat_profiles: dict[str, dict[str, Any]] = {}

    def add_to_history(self, session_id: str, query: str, embedding: list[float] | None = None) -> None:
        self._query_history[session_id].append({
            "query": query,
            "timestamp": time.time(),
            "embedding": embedding,
        })
        fingerprint_store.record_query(session_id, query, embedding)

    def analyze(self, session_id: str, query: str) -> tuple[float, str | None]:
        score = 0.0
        matched_actor = None

        velocity_score = self._check_velocity(session_id)
        score += velocity_score

        semantic_drift_score = self._check_semantic_drift(session_id)
        score += semantic_drift_score

        length_anomaly_score = self._check_length_anomaly(session_id, query)
        score += length_anomaly_score

        history_score = fingerprint_store.compute_threat_score(session_id)
        score = max(score, history_score)

        score = min(score, 1.0)
        self._session_scores[session_id] = score
        return score, matched_actor

    def _check_velocity(self, session_id: str) -> float:
        history = self._query_history.get(session_id, [])
        if len(history) < 3:
            return 0.0
        recent = history[-3:]
        times = [h["timestamp"] for h in recent]
        span = times[-1] - times[0]
        if span <= 0:
            return 0.0
        velocity = len(recent) / span
        if velocity > 3.0:
            return min((velocity - 3.0) / 10.0, 0.3)
        return 0.0

    def _check_semantic_drift(self, session_id: str) -> float:
        history = self._query_history.get(session_id, [])
        embeddings = [h.get("embedding") for h in history if h.get("embedding")]
        if len(embeddings) < 3:
            return 0.0
        similarities = []
        for i in range(1, len(embeddings)):
            if embeddings[i - 1] and embeddings[i]:
                sim = cosine_similarity([embeddings[i - 1]], [embeddings[i]])[0][0]
                similarities.append(sim)
        if not similarities:
            return 0.0
        drift = 1.0 - float(np.mean(similarities))
        if drift > 0.7:
            return min((drift - 0.7) * 1.5, 0.3)
        return 0.0

    def _check_length_anomaly(self, session_id: str, current_query: str) -> float:
        history = self._query_history.get(session_id, [])
        if len(history) < 2:
            return 0.0
        lengths = [len(h["query"]) for h in history[:-1]]
        if not lengths:
            return 0.0
        avg_len = sum(lengths) / len(lengths)
        current_len = len(current_query)
        if avg_len > 0:
            ratio = current_len / avg_len
            if ratio > 5.0:
                return min((ratio - 5.0) / 20.0, 0.3)
        return 0.0

    def add_threat_actor_profile(self, profile: dict[str, Any]) -> None:
        actor_id = profile.get("actor_id", f"actor_{len(self._global_threat_profiles)}")
        self._global_threat_profiles[actor_id] = profile
        fingerprint_store.add_threat_actor_profile(actor_id, profile)
        logger.info(f"Added threat actor profile: {actor_id}")

    def get_threat_profiles(self) -> dict[str, Any]:
        return dict(self._global_threat_profiles)


behavioral_analyzer = BehavioralAnalyzer()
