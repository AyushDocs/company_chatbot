from __future__ import annotations

import pytest

from db.models import DocumentVersion, ChunkMetadata, CacheEntry


def test_document_version_creation():
    doc = DocumentVersion(
        doc_id="doc-001",
        doc_name="test.pdf",
        doc_type="pdf",
        doc_version=1,
        file_hash="abc123",
        chunk_count=10,
    )
    assert doc.doc_id == "doc-001"
    assert doc.doc_version == 1
    assert doc.status == "active"


def test_chunk_metadata_creation():
    chunk = ChunkMetadata(
        chunk_id="chunk-001",
        doc_id="doc-001",
        chunk_index=0,
        content_hash="def456",
        token_count=250,
        heading_path="Section 1 > Subsection 1.1",
    )
    assert chunk.chunk_id == "chunk-001"
    assert chunk.heading_path == "Section 1 > Subsection 1.1"
    assert chunk.quality_score == 1.0


def test_cache_entry_defaults():
    entry = CacheEntry(
        query_hash="qhash123",
        query_text="test query",
        response_text="test response",
        doc_version=1,
        ttl=3600,
    )
    assert entry.access_count == 0
    assert entry.cache_version == 1
