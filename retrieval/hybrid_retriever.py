from __future__ import annotations

import logging
from typing import Any

from core.config import settings
from ingestion.embedding import dense_embedder, BM25Index
from ingestion.indexer import qdrant_indexer

logger = logging.getLogger(__name__)


def rrf_merge(
    results_a: list[dict[str, Any]],
    results_b: list[dict[str, Any]],
    k: int = 60,
) -> list[dict[str, Any]]:
    if not results_a:
        return results_b
    if not results_b:
        return results_a

    seen: dict[str, dict[str, Any]] = {}

    for rank, doc in enumerate(results_a):
        cid = doc.get("chunk_id", "")
        score = 1.0 / (k + rank + 1)
        doc["rrf_score"] = score
        if cid:
            seen[cid] = doc

    for rank, doc in enumerate(results_b):
        cid = doc.get("chunk_id", "")
        score = 1.0 / (k + rank + 1)
        if cid in seen:
            seen[cid]["rrf_score"] = seen[cid].get("rrf_score", 0.0) + score
            seen[cid]["dense_score"] = seen[cid].get("score", 0.0)
            seen[cid]["bm25_score"] = doc.get("bm25_score", 0.0)
        else:
            doc["rrf_score"] = score
            if cid:
                seen[cid] = doc

    merged = sorted(seen.values(), key=lambda x: -x.get("rrf_score", 0.0))
    for rank, doc in enumerate(merged):
        doc["rank"] = rank + 1
    return merged


class HybridRetriever:
    def __init__(self) -> None:
        self.top_k_initial = settings.top_k_initial
        self.top_k_rerank = settings.top_k_rerank
        self.rrf_k = settings.rrf_k
        self._bm25: BM25Index | None = None

    def _sync_bm25(self) -> None:
        self._bm25 = qdrant_indexer.get_bm25_index()

    async def retrieve(
        self,
        query: str,
        top_k: int | None = None,
        auth_level: int = 0,
    ) -> list[dict[str, Any]]:
        k = top_k or self.top_k_initial
        self._sync_bm25()

        query_embedding = dense_embedder.embed_query(query)

        dense_results = qdrant_indexer.search_dense(
            query_vector=query_embedding,
            top_k=k,
            auth_level=auth_level,
        )

        bm25_results: list[dict[str, Any]] = []
        if self._bm25:
            bm25_results = self._bm25.search(query, top_k=k)

        for dr in dense_results:
            dr["retrieval_type"] = "dense"
        for br in bm25_results:
            br["retrieval_type"] = "bm25"

        merged = rrf_merge(dense_results, bm25_results, k=self.rrf_k)

        if not merged:
            logger.info(f"No results found for: {query[:60]}...")
        else:
            logger.info(f"Hybrid retrieve: {len(merged)} results for: {query[:60]}...")

        return merged

    async def retrieve_dense_only(
        self,
        query: str,
        top_k: int | None = None,
        auth_level: int = 0,
    ) -> list[dict[str, Any]]:
        k = top_k or self.top_k_initial
        query_embedding = dense_embedder.embed_query(query)
        return qdrant_indexer.search_dense(query_embedding, k, auth_level)

    async def retrieve_bm25_only(
        self,
        query: str,
        top_k: int | None = None,
    ) -> list[dict[str, Any]]:
        k = top_k or self.top_k_initial
        self._sync_bm25()
        if self._bm25:
            return self._bm25.search(query, top_k=k)
        return []


hybrid_retriever = HybridRetriever()
