from __future__ import annotations

import hashlib
import uuid
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from auth.models import AuthContext, AuthLevel
from core.dependencies import get_current_user, get_db, require_auth_level
from monitoring.metrics import metrics

router = APIRouter(prefix="/documents", tags=["documents"])

_document_store: dict[str, dict[str, Any]] = {}


@router.post("/upload")
async def upload_document(
    file: UploadFile = File(...),
    auth: AuthContext = Depends(require_auth_level(AuthLevel.CONFIDENTIAL)),
    db: AsyncSession = Depends(get_db),
):
    content = await file.read()
    doc_id = str(uuid.uuid4())

    content_hash = hashlib.sha256(content).hexdigest()

    doc = {
        "doc_id": doc_id,
        "filename": file.filename,
        "size_bytes": len(content),
        "content_type": file.content_type,
        "content_hash": content_hash,
        "auth_level": auth.level.value,
        "uploaded_by": auth.user_id,
        "status": "processing",
    }
    _document_store[doc_id] = doc

    metrics.record_chunks("upload", 1)

    return {
        "status": "received",
        "doc_id": doc_id,
        "filename": file.filename,
        "size_bytes": len(content),
        "content_type": file.content_type,
    }


@router.get("")
async def list_documents(
    auth: AuthContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    docs = [
        {k: v for k, v in d.items() if k != "content_hash"}
        for d in _document_store.values()
        if d.get("auth_level", 0) <= auth.level.value
    ]
    return {"documents": docs, "total": len(docs)}


@router.get("/{doc_id}")
async def get_document(
    doc_id: str,
    auth: AuthContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    doc = _document_store.get(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    if doc.get("auth_level", 0) > auth.level.value:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    return {k: v for k, v in doc.items() if k != "content_hash"}


@router.delete("/{doc_id}")
async def delete_document(
    doc_id: str,
    auth: AuthContext = Depends(require_auth_level(AuthLevel.CLASSIFIED)),
    db: AsyncSession = Depends(get_db),
):
    if doc_id not in _document_store:
        raise HTTPException(status_code=404, detail="Document not found")
    _document_store[doc_id]["status"] = "tombstoned"
    return {"status": "tombstoned", "doc_id": doc_id}
