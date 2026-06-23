from __future__ import annotations

import datetime
from datetime import timezone

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.ext.asyncio import AsyncAttrs
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(AsyncAttrs, DeclarativeBase):
    pass


class DocumentVersion(Base):
    __tablename__ = "doc_versions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    doc_id = Column(String(255), unique=True, nullable=False, index=True)
    doc_name = Column(String(500), nullable=False)
    doc_type = Column(String(50), nullable=False)
    doc_version = Column(Integer, nullable=False)
    file_hash = Column(String(64), nullable=False)
    chunk_count = Column(Integer)
    auth_level = Column(Integer)
    source_path = Column(String(1000))
    created_at = Column(DateTime)
    updated_at = Column(DateTime)
    status = Column(String(20))

    chunks = relationship("ChunkMetadata", back_populates="document", cascade="all, delete-orphan")

    def __init__(self, **kwargs):
        defaults = {
            "doc_version": 1,
            "chunk_count": 0,
            "auth_level": 0,
            "source_path": "",
            "created_at": datetime.datetime.now(timezone.utc),
            "updated_at": datetime.datetime.now(timezone.utc),
            "status": "active",
        }
        defaults.update(kwargs)
        super().__init__(**defaults)


class ChunkMetadata(Base):
    __tablename__ = "chunk_metadata"

    id = Column(Integer, primary_key=True, autoincrement=True)
    chunk_id = Column(String(255), unique=True, nullable=False, index=True)
    doc_id = Column(String(255), ForeignKey("doc_versions.doc_id"), nullable=False)
    chunk_index = Column(Integer, nullable=False)
    heading_path = Column(String(1000))
    content_hash = Column(String(64), nullable=False)
    token_count = Column(Integer)
    auth_level = Column(Integer)
    source_type = Column(String(50))
    quality_score = Column(Float)
    created_at = Column(DateTime)

    document = relationship("DocumentVersion", back_populates="chunks")

    def __init__(self, **kwargs):
        defaults = {
            "heading_path": "",
            "token_count": 0,
            "auth_level": 0,
            "source_type": "text",
            "quality_score": 1.0,
            "created_at": datetime.datetime.now(timezone.utc),
        }
        defaults.update(kwargs)
        super().__init__(**defaults)


class CacheEntry(Base):
    __tablename__ = "cache_entries"

    id = Column(Integer, primary_key=True, autoincrement=True)
    query_hash = Column(String(64), unique=True, nullable=False, index=True)
    query_text = Column(Text, nullable=False)
    response_text = Column(Text)
    doc_version = Column(Integer)
    cache_version = Column(Integer)
    ttl = Column(Integer)
    created_at = Column(DateTime)
    last_accessed = Column(DateTime)
    access_count = Column(Integer)
    auth_level = Column(Integer)
    chunk_ids = Column(Text)

    def __init__(self, **kwargs):
        defaults = {
            "doc_version": 0,
            "cache_version": 1,
            "ttl": 3600,
            "created_at": datetime.datetime.now(timezone.utc),
            "last_accessed": datetime.datetime.now(timezone.utc),
            "access_count": 0,
            "auth_level": 0,
            "chunk_ids": "[]",
        }
        defaults.update(kwargs)
        super().__init__(**defaults)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(String(255), nullable=False, index=True)
    user_id = Column(String(255), nullable=False)
    query_hash = Column(String(64))
    response_hash = Column(String(64))
    threat_level = Column(Integer)
    jailbreak_type = Column(String(100))
    triggered_defenses = Column(Text)
    blockchain_tx_hash = Column(String(100))
    created_at = Column(DateTime)

    def __init__(self, **kwargs):
        defaults = {
            "threat_level": 0,
            "jailbreak_type": "",
            "triggered_defenses": "[]",
            "blockchain_tx_hash": "",
            "created_at": datetime.datetime.now(timezone.utc),
        }
        defaults.update(kwargs)
        super().__init__(**defaults)


class CostLog(Base):
    __tablename__ = "cost_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(String(255), nullable=False, index=True)
    session_id = Column(String(255))
    model = Column(String(100))
    tokens_in = Column(Integer)
    tokens_out = Column(Integer)
    cost = Column(Float)
    created_at = Column(DateTime)

    def __init__(self, **kwargs):
        defaults = {
            "tokens_in": 0,
            "tokens_out": 0,
            "cost": 0.0,
            "created_at": datetime.datetime.now(timezone.utc),
        }
        defaults.update(kwargs)
        super().__init__(**defaults)


class FeedbackLog(Base):
    __tablename__ = "feedback_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(String(255))
    query_hash = Column(String(64))
    response_hash = Column(String(64))
    rating = Column(String(10))
    user_correction = Column(Text)
    chunk_ids = Column(Text)
    created_at = Column(DateTime)

    def __init__(self, **kwargs):
        defaults = {
            "user_correction": "",
            "chunk_ids": "[]",
            "created_at": datetime.datetime.now(timezone.utc),
        }
        defaults.update(kwargs)
        super().__init__(**defaults)
