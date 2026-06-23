from __future__ import annotations

import logging
from typing import Any

from core.config import settings

logger = logging.getLogger(__name__)


class CrossEncoderReranker:
    def __init__(self, model_name: str = "") -> None:
        self.model_name = model_name or settings.hf_reranker_model
        self._model = None

    def _load(self):
        if self._model is None:
            try:
                from sentence_transformers import CrossEncoder
                self._model = CrossEncoder(self.model_name)
                logger.info(f"Loaded reranker: {self.model_name}")
            except Exception as e:
                logger.warning(f"Failed to load reranker {self.model_name}: {e}")
                self._model = None
        return self._model

    async def rerank(
        self,
        query: str,
        chunks: list[dict[str, Any]],
        top_k: int | None = None,
    ) -> list[dict[str, Any]]:
        if not chunks:
            return []

        model = self._load()
        k = top_k or settings.top_k_rerank
        k = min(k, len(chunks))

        if model is None:
            for rank, chunk in enumerate(chunks[:k]):
                chunk["rerank_score"] = chunk.get("rrf_score", chunk.get("score", 0.0))
                chunk["rank"] = rank + 1
            return chunks[:k]

        pairs = [(query, c["text"]) for c in chunks]
        try:
            scores = model.predict(pairs, show_progress_bar=False)
            scored = list(zip(scores, chunks))
            scored.sort(key=lambda x: -x[0])
            results = []
            for rank, (score, chunk) in enumerate(scored[:k]):
                chunk["rerank_score"] = float(score)
                chunk["rank"] = rank + 1
                results.append(chunk)
            logger.info(f"Reranked: {len(results)} results")
            return results
        except Exception as e:
            logger.warning(f"Reranker predict failed: {e}, falling back to RRF ranking")
            for rank, chunk in enumerate(chunks[:k]):
                chunk["rerank_score"] = chunk.get("rrf_score", chunk.get("score", 0.0))
                chunk["rank"] = rank + 1
            return chunks[:k]


reranker = CrossEncoderReranker()
