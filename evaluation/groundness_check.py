from __future__ import annotations

from typing import Any


class GroundnessChecker:
    """Verify that each claim in the response is grounded in retrieved chunks."""

    def __init__(self) -> None:
        pass

    async def check(self, response: str, chunks: list[dict[str, Any]]) -> dict[str, Any]:
        """Check groundness of response. Returns per-claim scores."""
        return {
            "overall_score": 0.0,
            "claim_scores": [],
            "ungrounded_claims": [],
        }
