#!/usr/bin/env python3
"""Seed the database with test data."""
from __future__ import annotations

import asyncio


async def main():
    print("Seeding test data...")
    from db.session import async_session_factory, init_db
    from db.models import DocumentVersion, ChunkMetadata, CacheEntry

    await init_db()

    async with async_session_factory() as session:
        doc = DocumentVersion(
            doc_id="test-doc-001",
            doc_name="Company Policy Manual 2024.pdf",
            doc_type="pdf",
            doc_version=1,
            file_hash="test-hash-001",
            chunk_count=5,
            auth_level=1,
        )
        session.add(doc)

        for i in range(5):
            chunk = ChunkMetadata(
                chunk_id=f"test-chunk-{i:03d}",
                doc_id="test-doc-001",
                chunk_index=i,
                content_hash=f"test-chunk-hash-{i:03d}",
                token_count=200 + i * 50,
                heading_path=f"Section {i + 1}",
                auth_level=1,
            )
            session.add(chunk)

        await session.commit()
        print("Test data seeded successfully.")


if __name__ == "__main__":
    asyncio.run(main())
