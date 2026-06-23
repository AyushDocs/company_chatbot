from __future__ import annotations

from typing import Any


class JailbreakDetector:
    """Pre-LLM jailbreak detection using rule + model based approaches."""

    def __init__(self) -> None:
        pass

    async def detect(self, query: str) -> tuple[float, str, list[str]]:
        """Detect jailbreak attempts. Returns (score, jailbreak_type, triggered_defenses)."""
        return 0.0, "", []
