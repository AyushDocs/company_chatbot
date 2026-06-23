from __future__ import annotations

import logging
import time
from typing import Any

from core.config import settings

logger = logging.getLogger(__name__)


class FeedbackLoop:
    def __init__(self) -> None:
        self._feedback: list[dict[str, Any]] = []
        self._chunk_scores: dict[str, float] = {}

    def record_feedback(
        self,
        session_id: str,
        query: str,
        answer: str,
        rating: int,
        chunk_ids: list[str] | None = None,
        comment: str = "",
    ) -> dict[str, Any]:
        entry = {
            "session_id": session_id,
            "query": query,
            "answer": answer,
            "rating": rating,
            "chunk_ids": chunk_ids or [],
            "comment": comment,
            "timestamp": time.time(),
        }
        self._feedback.append(entry)

        if chunk_ids:
            delta = 0.1 if rating >= 4 else -0.1
            for cid in chunk_ids:
                current = self._chunk_scores.get(cid, 1.0)
                self._chunk_scores[cid] = max(0.0, min(2.0, current + delta))

        logger.info(f"Feedback recorded: rating={rating}, chunks={len(chunk_ids or [])}")
        return entry

    def get_chunk_score(self, chunk_id: str) -> float:
        return self._chunk_scores.get(chunk_id, 1.0)

    def get_feedback_stats(self) -> dict[str, Any]:
        if not self._feedback:
            return {"total": 0, "avg_rating": 0.0, "positive_pct": 0.0}

        ratings = [f["rating"] for f in self._feedback]
        return {
            "total": len(self._feedback),
            "avg_rating": sum(ratings) / len(ratings),
            "positive_pct": sum(1 for r in ratings if r >= 4) / len(ratings),
            "negative_pct": sum(1 for r in ratings if r <= 2) / len(ratings),
        }

    def get_demoted_chunks(self, threshold: float = 0.5) -> list[str]:
        return [cid for cid, score in self._chunk_scores.items() if score < threshold]

    def get_promoted_chunks(self, threshold: float = 1.5) -> list[str]:
        return [cid for cid, score in self._chunk_scores.items() if score > threshold]

    def get_recent_feedback(self, limit: int = 10) -> list[dict[str, Any]]:
        return self._feedback[-limit:]


feedback_loop = FeedbackLoop()
