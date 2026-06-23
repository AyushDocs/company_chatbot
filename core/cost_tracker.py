from __future__ import annotations

import datetime
import logging
from collections import defaultdict
from typing import Any

from core.config import settings

logger = logging.getLogger(__name__)


class CostTracker:
    def __init__(self) -> None:
        self._costs: dict[str, list[dict[str, Any]]] = defaultdict(list)

    def record(
        self,
        user_id: str,
        model: str,
        prompt_tokens: int,
        completion_tokens: int,
        action: str = "chat",
    ) -> dict[str, Any]:
        cost = self._calculate_cost(model, prompt_tokens, completion_tokens)
        entry = {
            "user_id": user_id,
            "model": model,
            "action": action,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "cost_usd": cost,
            "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        }
        self._costs[user_id].append(entry)
        return entry

    def _calculate_cost(self, model: str, prompt_tokens: int, completion_tokens: int) -> float:
        rates = {
            "gpt-4o": (2.50 / 1_000_000, 10.00 / 1_000_000),
            "gpt-4o-mini": (0.15 / 1_000_000, 0.60 / 1_000_000),
            "text-embedding-3-large": (0.13 / 1_000_000, 0.0),
        }
        input_rate, output_rate = rates.get(model, (1.0 / 1_000_000, 3.0 / 1_000_000))
        return prompt_tokens * input_rate + completion_tokens * output_rate

    def get_daily_total(self, user_id: str) -> float:
        today = datetime.datetime.now(datetime.timezone.utc).date()
        return sum(
            entry["cost_usd"]
            for entry in self._costs[user_id]
            if entry["timestamp"][:10] == str(today)
        )

    def check_budget(self, user_id: str, level: int) -> bool:
        if not settings.budget_enabled:
            return True
        daily_totals = {
            0: settings.budget_daily_level0,
            1: settings.budget_daily_level1,
            2: settings.budget_daily_level2,
            3: settings.budget_daily_level3,
            4: settings.budget_daily_level4,
        }
        limit = daily_totals.get(level, 500.0)
        return self.get_daily_total(user_id) < limit

    def get_user_costs(self, user_id: str) -> list[dict[str, Any]]:
        return self._costs.get(user_id, [])


cost_tracker = CostTracker()
