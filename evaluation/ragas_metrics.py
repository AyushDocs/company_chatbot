from __future__ import annotations

import logging
from typing import Any

from openai import AsyncOpenAI

from core.config import settings

logger = logging.getLogger(__name__)


class RAGASEvaluator:
    def __init__(self) -> None:
        self._client = None

    @property
    def client(self) -> AsyncOpenAI:
        if self._client is None:
            self._client = AsyncOpenAI(api_key=settings.openai_api_key)
        return self._client

    async def faithfulness(self, question: str, answer: str, contexts: list[str]) -> float:
        if not contexts:
            return 0.0

        prompt = f"""Rate how faithful the answer is to the given contexts (0.0 to 1.0).
Faithfulness = the answer is fully supported by the contexts.

Question: {question}
Answer: {answer}
Contexts: {chr(10).join(contexts)}

Respond with only a number between 0.0 and 1.0:"""

        try:
            resp = await self.client.chat.completions.create(
                model=settings.openai_cheap_model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.0,
                max_tokens=10,
            )
            score = float(resp.choices[0].message.content.strip())
            return max(0.0, min(1.0, score))
        except Exception as e:
            logger.warning(f"Faithfulness evaluation failed: {e}")
            return 0.5

    async def relevancy(self, question: str, answer: str, contexts: list[str]) -> float:
        if not contexts:
            return 0.0

        prompt = f"""Rate how relevant the answer is to the question (0.0 to 1.0).
Relevancy = the answer directly addresses the question.

Question: {question}
Answer: {answer}

Respond with only a number between 0.0 and 1.0:"""

        try:
            resp = await self.client.chat.completions.create(
                model=settings.openai_cheap_model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.0,
                max_tokens=10,
            )
            score = float(resp.choices[0].message.content.strip())
            return max(0.0, min(1.0, score))
        except Exception as e:
            logger.warning(f"Relevancy evaluation failed: {e}")
            return 0.5

    async def context_precision(self, question: str, contexts: list[str]) -> float:
        if not contexts:
            return 0.0

        prompt = f"""Rate the precision of the retrieved contexts for the question (0.0 to 1.0).
Precision = the contexts are focused and relevant to the question.

Question: {question}
Contexts: {chr(10).join(contexts[:3])}

Respond with only a number between 0.0 and 1.0:"""

        try:
            resp = await self.client.chat.completions.create(
                model=settings.openai_cheap_model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.0,
                max_tokens=10,
            )
            score = float(resp.choices[0].message.content.strip())
            return max(0.0, min(1.0, score))
        except Exception as e:
            logger.warning(f"Context precision evaluation failed: {e}")
            return 0.5

    async def context_recall(self, question: str, answer: str, contexts: list[str]) -> float:
        if not contexts:
            return 0.0

        prompt = f"""Rate the recall of the retrieved contexts (0.0 to 1.0).
Recall = the contexts cover the key information needed to answer the question.

Question: {question}
Answer: {answer}
Contexts: {chr(10).join(contexts[:3])}

Respond with only a number between 0.0 and 1.0:"""

        try:
            resp = await self.client.chat.completions.create(
                model=settings.openai_cheap_model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.0,
                max_tokens=10,
            )
            score = float(resp.choices[0].message.content.strip())
            return max(0.0, min(1.0, score))
        except Exception as e:
            logger.warning(f"Context recall evaluation failed: {e}")
            return 0.5

    async def evaluate_all(
        self, question: str, answer: str, contexts: list[str]
    ) -> dict[str, float]:
        faith = await self.faithfulness(question, answer, contexts)
        rel = await self.relevancy(question, answer, contexts)
        prec = await self.context_precision(question, contexts)
        recall = await self.context_recall(question, answer, contexts)

        return {
            "faithfulness": faith,
            "relevancy": rel,
            "context_precision": prec,
            "context_recall": recall,
            "overall": (faith + rel + prec + recall) / 4.0,
        }


ragas_evaluator = RAGASEvaluator()
