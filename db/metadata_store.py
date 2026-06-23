from __future__ import annotations

import json
import time
import hashlib
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from db.models import CacheEntry, ChunkMetadata, DocumentVersion


# ─── Document Version Management ─────────────────────


async def get_doc_version(session: AsyncSession, doc_id: str) -> DocumentVersion | None:
    result = await session.execute(
        select(DocumentVersion).where(DocumentVersion.doc_id == doc_id)
    )
    return result.scalar_one_or_none()


async def upsert_doc_version(session: AsyncSession, doc_id: str, doc_name: str, doc_type: str,
                              file_hash: str, chunk_count: int, auth_level: int = 0,
                              source_path: str = "") -> DocumentVersion:
    existing = await get_doc_version(session, doc_id)
    if existing:
        existing.doc_version += 1
        existing.file_hash = file_hash
        existing.chunk_count = chunk_count
        existing.auth_level = auth_level
        existing.source_path = source_path
        existing.status = "active"
        await session.flush()
        return existing

    doc = DocumentVersion(
        doc_id=doc_id,
        doc_name=doc_name,
        doc_type=doc_type,
        doc_version=1,
        file_hash=file_hash,
        chunk_count=chunk_count,
        auth_level=auth_level,
        source_path=source_path,
    )
    session.add(doc)
    await session.flush()
    return doc


async def update_doc_status(session: AsyncSession, doc_id: str, status: str) -> None:
    await session.execute(
        update(DocumentVersion)
        .where(DocumentVersion.doc_id == doc_id)
        .values(status=status)
    )


# ─── Chunk Metadata ──────────────────────────────────


async def store_chunk_metadata(session: AsyncSession, doc_id: str, chunk_id: str,
                                chunk_index: int, content_hash: str, token_count: int,
                                auth_level: int = 0, heading_path: str = "",
                                source_type: str = "text") -> None:
    meta = ChunkMetadata(
        chunk_id=chunk_id,
        doc_id=doc_id,
        chunk_index=chunk_index,
        content_hash=content_hash,
        token_count=token_count,
        auth_level=auth_level,
        heading_path=heading_path,
        source_type=source_type,
    )
    session.add(meta)


async def get_chunks_by_doc(session: AsyncSession, doc_id: str) -> list[ChunkMetadata]:
    result = await session.execute(
        select(ChunkMetadata).where(ChunkMetadata.doc_id == doc_id)
    )
    return list(result.scalars().all())


async def tombstone_chunks(session: AsyncSession, doc_id: str) -> None:
    await session.execute(
        update(ChunkMetadata)
        .where(ChunkMetadata.doc_id == doc_id)
        .values(quality_score=-1.0)
    )


# ─── Cache Management ────────────────────────────────


def hash_query(query: str, auth_level: int = 0) -> str:
    content = f"{query}:{auth_level}".encode()
    return hashlib.sha256(content).hexdigest()


async def get_cache_entry(session: AsyncSession, query_hash: str) -> CacheEntry | None:
    result = await session.execute(
        select(CacheEntry).where(CacheEntry.query_hash == query_hash)
    )
    entry = result.scalar_one_or_none()
    if entry is None:
        return None

    now = time.time()
    age = now - entry.created_at.timestamp() if entry.created_at else 0
    if age > entry.ttl:
        await session.delete(entry)
        await session.flush()
        return None

    entry.access_count += 1
    await session.flush()
    return entry


async def set_cache_entry(session: AsyncSession, query_hash: str, query_text: str,
                           response_text: str, doc_version: int, auth_level: int = 0,
                           chunk_ids: list[str] | None = None, ttl: int = 3600) -> CacheEntry:
    entry = CacheEntry(
        query_hash=query_hash,
        query_text=query_text,
        response_text=response_text,
        doc_version=doc_version,
        cache_version=1,
        ttl=ttl,
        auth_level=auth_level,
        chunk_ids=json.dumps(chunk_ids or []),
    )
    session.add(entry)
    await session.flush()
    return entry


async def get_max_doc_version(session: AsyncSession) -> int:
    result = await session.execute(
        select(DocumentVersion.doc_version).order_by(DocumentVersion.doc_version.desc()).limit(1)
    )
    row = result.scalar_one_or_none()
    return row or 0
