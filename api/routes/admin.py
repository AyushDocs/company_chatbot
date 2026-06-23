from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from auth.models import AuthContext, AuthLevel
from core.dependencies import get_current_user, get_db, require_auth_level
from core.cost_tracker import cost_tracker
from evaluation.feedback_loop import feedback_loop
from monitoring.metrics import metrics

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/stats")
async def admin_stats(
    auth: AuthContext = Depends(require_auth_level(AuthLevel.RESTRICTED)),
    db: AsyncSession = Depends(get_db),
):
    feedback_stats = feedback_loop.get_feedback_stats()
    return {
        "total_documents": 0,
        "total_chunks": 0,
        "total_queries_today": 0,
        "jailbreak_blocked_today": 0,
        "feedback": feedback_stats,
    }


@router.get("/budget")
async def budget_info(
    auth: AuthContext = Depends(require_auth_level(AuthLevel.RESTRICTED)),
):
    daily_total = cost_tracker.get_daily_total(auth.user_id)
    return {"daily_cost": daily_total, "user_id": auth.user_id}


@router.get("/budget/{user_id}")
async def user_budget(
    user_id: str,
    auth: AuthContext = Depends(require_auth_level(AuthLevel.CLASSIFIED)),
):
    daily_total = cost_tracker.get_daily_total(user_id)
    return {"daily_cost": daily_total, "user_id": user_id}


@router.post("/cache/flush")
async def flush_cache(
    auth: AuthContext = Depends(require_auth_level(AuthLevel.CLASSIFIED)),
    db: AsyncSession = Depends(get_db),
):
    return {"status": "cache_flushed"}
