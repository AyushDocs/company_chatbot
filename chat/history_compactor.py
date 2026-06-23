from __future__ import annotations

import logging
from typing import Any

from core.config import settings

logger = logging.getLogger(__name__)


class HistoryCompactor:
    def __init__(self, cheap_llm=None) -> None:
        self._llm = cheap_llm

    async def compact(self, history: list[dict[str, Any]], max_tokens: int = 1024) -> str:
        if not history:
            return ""

        recent = history[-settings.history_compact_after:] if len(history) > settings.history_compact_after else history

        total_tokens = sum(len(h.get("content", "").split()) for h in recent)

        if total_tokens <= max_tokens:
            return self._format_history(recent)

        return await self._llm_compact(history, max_tokens)

    def _format_history(self, history: list[dict[str, Any]]) -> str:
        lines = []
        for h in history:
            role = h.get("role", "user")
            content = h.get("content", "")
            lines.append(f"{role.capitalize()}: {content}")
        return "\n".join(lines)

    async def _llm_compact(self, history: list[dict[str, Any]], max_tokens: int) -> str:
        if self._llm is None:
            return self._format_history(history[-settings.history_compact_after:])

        text = self._format_history(history)
        prompt = f"""Compress the following conversation history into a concise summary.
Keep all important facts, entities, dates, numbers, and user preferences.
Output only the summary, nothing else.

Conversation:
{text}

Summary:"""

        try:
            resp = await self._llm.ainvoke([{"role": "user", "content": prompt}])
            summary = resp.content.strip()
            logger.info(f"Compacted {len(history)} turns into {len(summary)} chars")
            return summary
        except Exception as e:
            logger.warning(f"History compaction failed: {e}")
            return self._format_history(history[-settings.history_compact_after:])


history_compactor = HistoryCompactor()
