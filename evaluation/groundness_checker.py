from __future__ import annotations

import logging
from typing import Any

from openai import AsyncOpenAI

from core.config import settings

logger = logging.getLogger(__name__)


class GroundnessChecker:
    def __init__(self) -> None:
        self._client = None

    @property
    def client(self) -> AsyncOpenAI:
        if self._client is None:
            self._client = AsyncOpenAI(api_key=settings.openai_api_key)
        return self._client

    async def check_claim(self, claim: str, contexts: list[str]) -> dict[str, Any]:
        if not contexts:
            return {"grounded": False, "score": 0.0, "reason": "No contexts provided"}

        prompt = f"""Check if the following claim is grounded in the provided contexts.

Claim: {claim}

Contexts:
{chr(10).join(contexts[:3])}

Respond in JSON format:
{{"grounded": <true/false>, "score": <0.0-1.0>, "supporting_evidence": "<quote from context if grounded>", "reason": "<explanation>"}}"""

        try:
            resp = await self.client.chat.completions.create(
                model=settings.openai_cheap_model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.0,
                max_tokens=200,
                response_format={"type": "json_object"},
            )
            import json
            result = json.loads(resp.choices[0].message.content)
            return {
                "grounded": result.get("grounded", False),
                "score": result.get("score", 0.0),
                "supporting_evidence": result.get("supporting_evidence", ""),
                "reason": result.get("reason", ""),
            }
        except Exception as e:
            logger.warning(f"Groundness check failed: {e}")
            return {"grounded": False, "score": 0.0, "reason": "evaluation failed"}

    async def check_response(self, response: str, contexts: list[str]) -> dict[str, Any]:
        sentences = [s.strip() for s in response.split(".") if s.strip()]

        if not sentences:
            return {"overall_score": 0.0, "claims": []}

        results = []
        for sentence in sentences[:5]:
            result = await self.check_claim(sentence, contexts)
            results.append({
                "claim": sentence,
                **result,
            })

        overall = sum(r["score"] for r in results) / len(results) if results else 0.0

        return {
            "overall_score": overall,
            "claims": results,
            "grounded_claims": sum(1 for r in results if r["grounded"]),
            "total_claims": len(results),
        }


groundness_checker = GroundnessChecker()
