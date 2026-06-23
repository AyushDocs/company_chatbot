from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict
from sqlalchemy.ext.asyncio import AsyncSession

from auth.models import AuthContext
from core.dependencies import get_current_user, get_db
from evaluation.feedback_loop import feedback_loop
from monitoring.metrics import metrics

router = APIRouter(prefix="/feedback", tags=["feedback"])


class FeedbackRequest(BaseModel):
    session_id: str
    query: str = ""
    answer: str = ""
    rating: int  # 1-5
    chunk_ids: list[str] = []
    comment: str = ""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "session_id": "session-abc-123",
                "query": "What is the Q3 budget?",
                "answer": "The Q3 budget is $5M.",
                "rating": 5,
                "chunk_ids": ["chunk-001", "chunk-002"],
                "comment": "Very helpful response!",
            }
        }
    )


class FeedbackResponse(BaseModel):
    status: str
    message: str

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "status": "recorded",
                "message": "Thank you for your feedback (rating: 5)",
            }
        }
    )


@router.post("", response_model=FeedbackResponse)
async def submit_feedback(
    req: FeedbackRequest,
    auth: AuthContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    feedback_loop.record_feedback(
        session_id=req.session_id,
        query=req.query,
        answer=req.answer,
        rating=req.rating,
        chunk_ids=req.chunk_ids,
        comment=req.comment,
    )
    metrics.record_feedback(req.rating)

    return FeedbackResponse(
        status="recorded",
        message=f"Thank you for your feedback (rating: {req.rating})",
    )


@router.get("/stats")
async def feedback_stats(
    auth: AuthContext = Depends(get_current_user),
):
    return feedback_loop.get_feedback_stats()


@router.get("/recent")
async def recent_feedback(
    limit: int = 10,
    auth: AuthContext = Depends(get_current_user),
):
    return {"feedback": feedback_loop.get_recent_feedback(limit)}
