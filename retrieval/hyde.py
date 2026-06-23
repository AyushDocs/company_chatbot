from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)

HYDE_PROMPT = """Given a question, write a hypothetical document that would contain the exact answer to the question.
This is not a final answer — write a factual, informative document excerpt that answers the question directly.

Question: {query}

Hypothetical document:"""


class HYDE:
    def __init__(self) -> None:
        self._client = None
        self._enabled = True

    def _get_client(self):
        if self._client is None:
            try:
                from openai import AsyncOpenAI
                from core.config import settings
                self._client = AsyncOpenAI(api_key=settings.openai_api_key)
            except Exception as e:
                logger.warning(f"OpenAI client not available for HYDE: {e}")
                self._client = None
        return self._client

    async def generate_hypothetical_doc(self, query: str) -> str:
        if not self._enabled:
            return query

        client = self._get_client()
        if client is None:
            return query

        try:
            from core.config import settings
            resp = await client.chat.completions.create(
                model=settings.openai_cheap_model,
                messages=[
                    {"role": "system", "content": "You are a document retrieval assistant. Generate hypothetical documents."},
                    {"role": "user", "content": HYDE_PROMPT.format(query=query)},
                ],
                max_tokens=300,
                temperature=0.3,
            )
            hypo = resp.choices[0].message.content.strip()
            if hypo:
                logger.info(f"HYDE generated {len(hypo)} chars for: {query[:40]}...")
                return hypo
        except Exception as e:
            logger.warning(f"HYDE generation failed: {e}")

        return query


hyde = HYDE()
