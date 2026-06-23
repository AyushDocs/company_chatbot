from __future__ import annotations

from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from db.models import CostLog


MODEL_COST_PER_1K_INPUT = {
    "gpt-4o": 0.0025,
    "gpt-4o-mini": 0.00015,
    "text-embedding-3-large": 0.00013,
}

MODEL_COST_PER_1K_OUTPUT = {
    "gpt-4o": 0.01,
    "gpt-4o-mini": 0.0006,
}


def calculate_cost(model: str, tokens_in: int, tokens_out: int) -> float:
    input_cost = MODEL_COST_PER_1K_INPUT.get(model, 0.0) * tokens_in / 1000
    output_cost = MODEL_COST_PER_1K_OUTPUT.get(model, 0.0) * tokens_out / 1000
    return input_cost + output_cost


async def record_cost(
    session: AsyncSession,
    user_id: str,
    session_id: str,
    model: str,
    tokens_in: int,
    tokens_out: int,
) -> float:
    cost = calculate_cost(model, tokens_in, tokens_out)
    log = CostLog(
        user_id=user_id,
        session_id=session_id,
        model=model,
        tokens_in=tokens_in,
        tokens_out=tokens_out,
        cost=cost,
    )
    session.add(log)
    return cost
