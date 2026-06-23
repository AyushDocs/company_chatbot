from __future__ import annotations

import time
from typing import Any

from fastapi import APIRouter, Response

from prometheus_client import generate_latest, CONTENT_TYPE_LATEST

from monitoring.metrics import metrics
from evaluation.feedback_loop import feedback_loop
from core.cost_tracker import cost_tracker

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/metrics")
async def prometheus_metrics():
    return Response(
        content=generate_latest(),
        media_type=CONTENT_TYPE_LATEST,
    )


@router.get("/dashboard")
async def dashboard() -> dict[str, Any]:
    feedback_stats = feedback_loop.get_feedback_stats()
    recent_feedback = feedback_loop.get_recent_feedback(10)
    demoted = feedback_loop.get_demoted_chunks()
    promoted = feedback_loop.get_promoted_chunks()

    return {
        "feedback": feedback_stats,
        "recent_feedback": recent_feedback,
        "demoted_chunks": len(demoted),
        "promoted_chunks": len(promoted),
        "top_demoted": demoted[:5],
        "top_promoted": promoted[:5],
    }


@router.get("/costs/{user_id}")
async def user_costs(user_id: str) -> dict[str, Any]:
    costs = cost_tracker.get_user_costs(user_id)
    daily_total = cost_tracker.get_daily_total(user_id)
    return {
        "user_id": user_id,
        "daily_total_usd": daily_total,
        "entries": costs[-20:],
    }
