from __future__ import annotations

import datetime
import logging
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update

from core.config import settings
from db.models import DocumentVersion, ChunkMetadata

logger = logging.getLogger(__name__)


class DocumentLifecycle:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def check_stale(self) -> list[DocumentVersion]:
        cutoff = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=settings.doc_stale_days)
        result = await self.session.execute(
            select(DocumentVersion)
            .where(DocumentVersion.status == "active")
            .where(DocumentVersion.updated_at < cutoff)
        )
        docs = list(result.scalars().all())
        for doc in docs:
            doc.status = "stale"
            logger.info(f"Marked stale: {doc.doc_id} ({doc.doc_name})")
        await self.session.flush()
        return docs

    async def archive_stale(self) -> list[DocumentVersion]:
        cutoff = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=settings.doc_archive_days)
        result = await self.session.execute(
            select(DocumentVersion)
            .where(DocumentVersion.status == "stale")
            .where(DocumentVersion.updated_at < cutoff)
        )
        docs = list(result.scalars().all())
        for doc in docs:
            doc.status = "archived"
            logger.info(f"Archived: {doc.doc_id} ({doc.doc_name})")
        await self.session.flush()
        return docs

    async def tombstone_document(self, doc_id: str) -> bool:
        result = await self.session.execute(
            select(DocumentVersion).where(DocumentVersion.doc_id == doc_id)
        )
        doc = result.scalar_one_or_none()
        if doc is None:
            return False
        doc.status = "tombstoned"
        await self.session.execute(
            update(ChunkMetadata)
            .where(ChunkMetadata.doc_id == doc_id)
            .values(quality_score=-1.0)
        )
        await self.session.flush()
        logger.info(f"Tombstoned: {doc_id} ({doc.doc_name})")
        return True

    async def resolve_conflict(self, chunk_a: dict[str, Any], chunk_b: dict[str, Any]) -> dict[str, Any]:
        recency_weight = 0.4
        authority_weight = 0.4
        feedback_weight = 0.2

        if chunk_a.get("doc_version", 0) >= chunk_b.get("doc_version", 0):
            recency_score = chunk_a.get("doc_version", 0)
        else:
            recency_score = chunk_b.get("doc_version", 0)

        source_authority = {"pdf": 1.0, "docx": 0.9, "html": 0.6, "email": 0.4, "text": 0.5, "code": 0.7}
        auth_a = source_authority.get(chunk_a.get("file_type", ""), 0.5)
        auth_b = source_authority.get(chunk_b.get("file_type", ""), 0.5)

        score_a = (
            recency_weight * (chunk_a.get("doc_version", 1) / max(recency_score, 1))
            + authority_weight * auth_a
            + feedback_weight * chunk_a.get("quality_score", 1.0)
        )
        score_b = (
            recency_weight * (chunk_b.get("doc_version", 1) / max(recency_score, 1))
            + authority_weight * auth_b
            + feedback_weight * chunk_b.get("quality_score", 1.0)
        )

        return chunk_a if score_a >= score_b else chunk_b
