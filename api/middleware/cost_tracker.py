from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta

from auth.models import AuthLevel
from core.config import settings


class CostTracker:
    def __init__(self) -> None:
        self._daily: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))

    def record_cost(self, user_id: str, model: str, tokens_in: int, tokens_out: int) -> float:
        cost = (tokens_in * 0.0000025 + tokens_out * 0.00001)
        today_key = date.today().isoformat()
        user_key = f"{user_id}:{today_key}"
        self._daily[user_key][model] += cost
        return cost

    def get_daily_cost(self, user_id: str) -> float:
        today_key = date.today().isoformat()
        user_key = f"{user_id}:{today_key}"
        return sum(self._daily[user_key].values())

    def check_budget(self, user_id: str, auth_level: AuthLevel) -> bool:
        if not settings.budget_enabled:
            return True

        limits = {
            0: settings.budget_daily_level0,
            1: settings.budget_daily_level1,
            2: settings.budget_daily_level2,
            3: settings.budget_daily_level3,
            4: settings.budget_daily_level4,
        }
        limit = limits.get(auth_level.value, 0.0)
        if limit <= 0:
            return False
        return self.get_daily_cost(user_id) < limit


cost_tracker = CostTracker()
