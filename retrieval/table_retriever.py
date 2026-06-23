from __future__ import annotations

from typing import Any

from core.config import settings
from ingestion.indexer import qdrant_indexer


class TableRetriever:
    def __init__(self) -> None:
        self.collection = settings.qdrant_collection

    async def retrieve(self, query: str, top_k: int = 10, auth_level: int = 0) -> list[dict[str, Any]]:
        from ingestion.embedding import dense_embedder
        query_embedding = dense_embedder.embed_query(query)

        from qdrant_client.http import models as qmodels
        query_filter = qmodels.Filter(
            must=[
                qmodels.FieldCondition(
                    key="source_type",
                    match=qmodels.MatchValue(value="table"),
                ),
            ],
        )
        if auth_level > 0:
            query_filter.must.append(
                qmodels.FieldCondition(
                    key="auth_level",
                    match=qmodels.MatchValue(value=auth_level),
                ),
            )

        results = qdrant_indexer.client.search(
            collection_name=self.collection,
            query_vector=query_embedding,
            limit=top_k,
            query_filter=query_filter,
            with_payload=True,
        )
        return [
            {**r.payload, "score": r.score, "retrieval_score": r.score, "retrieval_type": "table"}
            for r in results
        ]
