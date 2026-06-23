from __future__ import annotations

import json
import logging
import uuid
from typing import Any, AsyncGenerator

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict
from sqlalchemy.ext.asyncio import AsyncSession

from auth.models import AuthContext, AuthLevel
from core.cost_tracker import cost_tracker
from core.dependencies import get_current_user, get_db, require_auth_level
from core.exceptions import BudgetExceededError, InsufficientKnowledgeError, JailbreakDetectedError
from core.config import settings
from security.layered_defense import layered_defense
from chat.entity_tracker import entity_tracker
from chat.history_compactor import history_compactor
from chat.prompt_builder import PromptBuilder
from chat.response_streamer import response_streamer

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/chat", tags=["chat"])


class ChatRequest(BaseModel):
    query: str
    session_id: str = ""
    stream: bool = True
    auth_level: int = 0

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "query": "What is the Q3 budget for engineering?",
                "session_id": "session-abc-123",
                "stream": False,
            }
        }
    )


class ChatResponse(BaseModel):
    answer: str
    session_id: str
    chunks: list[dict] = []
    citations: list[dict] = []
    groundness_score: float = 0.0

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "answer": "The Q3 budget for engineering is $5M as stated in the Finance report.",
                "session_id": "session-abc-123",
                "citations": [],
                "groundness_score": 0.95,
            }
        }
    )


async def _run_react_agent(
    query: str,
    auth: AuthContext,
    session_id: str,
    history: str,
    entities: list[dict[str, Any]],
    streamer: Any,
) -> dict[str, Any]:
    prompt_builder = PromptBuilder()
    messages = prompt_builder.build(
        query=query,
        auth=auth,
        chunks=[],
        history=history,
        entities=entities,
    )
    if streamer:
        await streamer.stream_thought("Query received. Analyzing user intent and searching knowledge base.")
    return {
        "answer": "I don't know.",
        "chunks": [],
        "citations": [],
        "groundness_score": 0.0,
    }


async def _stream_chat(
    req: ChatRequest,
    auth: AuthContext,
) -> AsyncGenerator[str, None]:
    session_id = req.session_id or str(uuid.uuid4())

    if not cost_tracker.check_budget(auth.user_id, auth.level.value):
        raise BudgetExceededError(f"Daily budget exceeded for {auth.level.name} user.")

    await layered_defense.check_pre_llm(req.query, auth, session_id)

    entities = entity_tracker.get_active_entities(session_id)
    compacted_history = await history_compactor.compact([])

    result = await _run_react_agent(
        req.query, auth, session_id, compacted_history, entities, response_streamer
    )

    is_safe, cleaned = await layered_defense.validate_output(req.query, result["answer"], auth)

    if not is_safe:
        await response_streamer.stream_error("Response blocked by security validation.")
        yield "data: " + json.dumps({"type": "error", "message": "Response blocked by security validation."}) + "\n\n"
        return

    result["answer"] = cleaned

    entity_tracker.extract(req.query, session_id)
    if cleaned:
        entity_tracker.extract(cleaned, session_id)

    cost_tracker.record(
        user_id=auth.user_id,
        model=settings.openai_model,
        prompt_tokens=len(req.query.split()),
        completion_tokens=len(cleaned.split()),
    )

    yield "data: " + json.dumps({"type": "token", "content": cleaned}) + "\n\n"
    yield "data: " + json.dumps({"type": "final", "answer": cleaned, "session_id": session_id}) + "\n\n"


@router.post("")
async def chat(
    req: ChatRequest,
    request: Request,
    auth: AuthContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    session_id = req.session_id or str(uuid.uuid4())

    if not cost_tracker.check_budget(auth.user_id, auth.level.value):
        raise BudgetExceededError(f"Daily budget exceeded for {auth.level.name} user.")

    await layered_defense.check_pre_llm(req.query, auth, session_id)

    entities = entity_tracker.get_active_entities(session_id)
    compacted_history = await history_compactor.compact([])

    result = await _run_react_agent(req.query, auth, session_id, compacted_history, entities, None)

    is_safe, cleaned = await layered_defense.validate_output(req.query, result["answer"], auth)

    entity_tracker.extract(req.query, session_id)
    if cleaned:
        entity_tracker.extract(cleaned, session_id)

    cost_tracker.record(
        user_id=auth.user_id,
        model=settings.openai_model,
        prompt_tokens=len(req.query.split()),
        completion_tokens=len(cleaned.split()),
    )

    return ChatResponse(
        answer=cleaned,
        session_id=session_id,
        chunks=result.get("chunks", []),
        citations=result.get("citations", []),
        groundness_score=result.get("groundness_score", 0.0),
    )


@router.post("/stream")
async def chat_stream(
    req: ChatRequest,
    request: Request,
    auth: AuthContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not req.stream:
        return await chat(req, request, auth, db)

    return StreamingResponse(
        _stream_chat(req, auth),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
