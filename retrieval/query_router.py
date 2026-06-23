from __future__ import annotations

import logging
import re
from enum import Enum
from typing import Any

logger = logging.getLogger(__name__)


class QueryIntent(str, Enum):
    CASUAL = "casual"
    FACT_LOOKUP = "fact_lookup"
    SUMMARIZATION = "summarization"
    CODE = "code"
    TABLE_QUESTION = "table_question"
    MATH_CALC = "math_calc"
    FINANCIAL = "financial"
    UNKNOWN = "unknown"


class QueryRouter:
    def __init__(self) -> None:
        self._client = None

    def _get_client(self):
        if self._client is None:
            try:
                from openai import AsyncOpenAI
                from core.config import settings
                self._client = AsyncOpenAI(api_key=settings.openai_api_key)
            except Exception:
                self._client = None
        return self._client

    async def classify(self, query: str) -> QueryIntent:
        rule_based = self._rule_based_classify(query)
        if rule_based is not None:
            return rule_based

        llm_result = await self._llm_classify(query)
        if llm_result is not None:
            return llm_result

        return QueryIntent.FACT_LOOKUP

    def _rule_based_classify(self, query: str) -> QueryIntent | None:
        q = query.lower().strip()

        greetings = {"hi", "hello", "hey", "good morning", "good afternoon", "good evening", "thanks", "thank you", "bye", "goodbye"}
        if q and (q.split()[0] in greetings or q in greetings):
            return QueryIntent.CASUAL

        code_patterns = [
            r'(write|create|implement|code|function|class|method|debug|refactor)\s+(a|an|the|this)\s+\w+',
            r'(how\s+do\s+I|show\s+me|find\s+the)\s+code',
            r'(python|javascript|java|go|rust|typescript|sql)\s+(code|function|script)',
        ]
        for pat in code_patterns:
            if re.search(pat, q):
                return QueryIntent.CODE

        math_patterns = [
            r'\b(calculate|compute|sum|average|mean|median|std|deviation)\b',
            r'[\d\s]*[+\-*/][\d\s]*=',
            r'\b(solve|equation|formula)\b',
        ]
        for pat in math_patterns:
            if re.search(pat, q):
                return QueryIntent.MATH_CALC

        financial_patterns = [
            r'\b(revenue|profit|loss|earnings|ebitda|income|balance.sheet|cash.flow|financial)\b.*\b(q[1-4]|quarter|year|annual|fy)\b',
            r'\b(budget|forecast|fiscal)\b',
        ]
        for pat in financial_patterns:
            if re.search(pat, q):
                return QueryIntent.FINANCIAL

        table_patterns = [
            r'\b(table|chart|spreadsheet|column|row|grid)\b',
            r'\b(compare|comparison|vs\.?|versus)\s',
            r'\b(list|show|display)\s+(all|every|each|the)\s+\w+',
        ]
        for pat in table_patterns:
            if re.search(pat, q):
                return QueryIntent.TABLE_QUESTION

        summary_patterns = [
            r'\b(summarize|summary|overview|give me the gist|tl;dr|recap|brief)\b',
            r'\bwhat\s+is\s+(the\s+)?(document|report|article|file)\s+about\b',
        ]
        for pat in summary_patterns:
            if re.search(pat, q):
                return QueryIntent.SUMMARIZATION

        gibberish = [
            r'^[a-z]{1,2}$',
            r'^[^a-zA-Z0-9\s]+$',
            r'^(x+|asdf|test|sd+|lol|wtf)$',
        ]
        if not q or any(re.match(pat, q) for pat in gibberish):
            return QueryIntent.UNKNOWN

        return None

    async def _llm_classify(self, query: str) -> QueryIntent | None:
        client = self._get_client()
        if client is None:
            return None

        prompt = """Classify the following query into exactly one category:
- casual: greeting, thanks, chitchat
- fact_lookup: asking for specific information from documents
- summarization: asking for a summary or overview
- code: asking about writing or finding code
- table_question: asking about tabular data or comparisons
- math_calc: asking for calculations or math
- financial: asking about financial data
- unknown: gibberish or unclear

Reply with ONLY the category name, nothing else.

Query: {query}
Category:"""

        try:
            from core.config import settings
            resp = await client.chat.completions.create(
                model=settings.openai_cheap_model,
                messages=[
                    {"role": "user", "content": prompt.format(query=query)},
                ],
                max_tokens=20,
                temperature=0.0,
            )
            label = resp.choices[0].message.content.strip().lower()
            for intent in QueryIntent:
                if intent.value == label:
                    return intent
            return QueryIntent.FACT_LOOKUP
        except Exception as e:
            logger.warning(f"LLM query classification failed: {e}")
            return None


query_router = QueryRouter()
