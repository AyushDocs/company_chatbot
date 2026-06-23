from __future__ import annotations

import hashlib
import logging
from typing import Any

from core.config import settings
from ingestion.embedding import dense_embedder, BM25Index

logger = logging.getLogger(__name__)


class QdrantIndexer:
    def __init__(self) -> None:
        self._client = None
        self.collection_name = settings.qdrant_collection
        self._bm25 = BM25Index()
        self._dense_dim = 0

    @property
    def client(self):
        if self._client is None:
            from qdrant_client import QdrantClient
            self._client = QdrantClient(
                host=settings.qdrant_host,
                port=settings.qdrant_port,
                api_key=settings.qdrant_api_key or None,
            )
            self._dense_dim = dense_embedder.dimension
        return self._client

    def _qmodels(self):
        from qdrant_client.http import models as qmodels
        return qmodels

    def ensure_collection(self) -> None:
        qmodels = self._qmodels()
        collections = self.client.get_collections().collections
        names = [c.name for c in collections]

        if self.collection_name not in names:
            from qdrant_client.http.models import Distance, VectorParams
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(size=self._dense_dim, distance=Distance.COSINE),
                optimizers_config=qmodels.OptimizersConfigDiff(
                    indexing_threshold=0,
                ),
            )
            self.client.create_payload_index(
                collection_name=self.collection_name,
                field_name="doc_id",
                field_schema=qmodels.PayloadSchemaType.KEYWORD,
            )
            self.client.create_payload_index(
                collection_name=self.collection_name,
                field_name="auth_level",
                field_schema=qmodels.PayloadSchemaType.INTEGER,
            )
            self.client.create_payload_index(
                collection_name=self.collection_name,
                field_name="source_type",
                field_schema=qmodels.PayloadSchemaType.KEYWORD,
            )
            logger.info(f"Created collection: {self.collection_name}")
        else:
            logger.info(f"Collection exists: {self.collection_name}")

    def index_chunks(self, chunks: list[dict[str, Any]]) -> int:
        if not chunks:
            return 0

        self.ensure_collection()
        qmodels = self._qmodels()

        texts = [c["text"] for c in chunks]
        embeddings = dense_embedder.embed(texts)

        points: list = []
        for i, chunk in enumerate(chunks):
            chunk_id = chunk.get("chunk_id", hashlib.md5(chunk["text"].encode()).hexdigest()[:16])
            point_id = hashlib.md5(chunk_id.encode()).hexdigest()[:16]
            points.append(qmodels.PointStruct(
                id=point_id,
                vector=embeddings[i],
                payload={
                    "chunk_id": chunk_id,
                    "doc_id": chunk.get("doc_id", ""),
                    "file_path": chunk.get("file_path", ""),
                    "file_name": chunk.get("file_name", ""),
                    "file_type": chunk.get("file_type", ""),
                    "text": chunk["text"],
                    "heading_path": chunk.get("heading_path", ""),
                    "page_num": chunk.get("page_num", 0),
                    "token_count": chunk.get("token_count", 0),
                    "auth_level": chunk.get("auth_level", 0),
                    "source_type": chunk.get("source_type", "text"),
                    "content_hash": chunk.get("content_hash", ""),
                },
            ))

        self.client.upsert(
            collection_name=self.collection_name,
            points=points,
            wait=True,
        )

        self._rebuild_bm25(chunks)
        logger.info(f"Indexed {len(points)} chunks")
        return len(points)

    def _rebuild_bm25(self, chunks: list[dict[str, Any]]) -> None:
        self._bm25 = BM25Index()
        self._bm25.add_documents(chunks)

    def delete_document_chunks(self, doc_id: str) -> int:
        qmodels = self._qmodels()
        self.client.delete(
            collection_name=self.collection_name,
            points_selector=qmodels.FilterSelector(
                filter=qmodels.Filter(
                    must=[
                        qmodels.FieldCondition(
                            key="doc_id",
                            match=qmodels.MatchValue(value=doc_id),
                        ),
                    ],
                ),
            ),
            wait=True,
        )
        logger.info(f"Deleted chunks for doc {doc_id}")
        return 0

    def search_dense(self, query_vector: list[float], top_k: int = 50, auth_level: int = 0) -> list[dict[str, Any]]:
        qmodels = self._qmodels()
        query_filter = None
        if auth_level > 0:
            query_filter = qmodels.Filter(
                must=[
                    qmodels.FieldCondition(
                        key="auth_level",
                        match=qmodels.MatchValue(value=auth_level),
                    ),
                ],
            )

        results = self.client.search(
            collection_name=self.collection_name,
            query_vector=query_vector,
            limit=top_k,
            query_filter=query_filter,
            with_payload=True,
        )
        return [
            {
                **r.payload,
                "score": r.score,
                "retrieval_score": r.score,
            }
            for r in results
        ]

    def search_bm25(self, query: str, top_k: int = 50) -> list[dict[str, Any]]:
        return self._bm25.search(query, top_k=top_k)

    def get_bm25_index(self) -> BM25Index:
        return self._bm25


qdrant_indexer = QdrantIndexer()
