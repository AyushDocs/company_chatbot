from __future__ import annotations

import json
import logging
import re
from collections import defaultdict
from typing import Any

logger = logging.getLogger(__name__)


class EntityTracker:
    def __init__(self) -> None:
        self._entities: dict[str, list[dict[str, Any]]] = defaultdict(list)

    def extract(self, text: str, session_id: str = "") -> list[dict[str, Any]]:
        entities = self._extract_entities(text)

        if session_id:
            for entity in entities:
                if not any(
                    e["name"] == entity["name"] and e["type"] == entity["type"]
                    for e in self._entities[session_id]
                ):
                    self._entities[session_id].append(entity)

        return entities

    def _extract_entities(self, text: str) -> list[dict[str, Any]]:
        entities: list[dict[str, Any]] = []

        # Dates
        date_patterns = [
            (r'\b(\d{4}-\d{2}-\d{2})\b', "date"),
            (r'\b(Q[1-4]\s+\d{4})\b', "quarter"),
            (r'\b(\d{1,2}/\d{1,2}/\d{4})\b', "date"),
            (r'\b(January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4}\b', "date"),
        ]
        for pat, etype in date_patterns:
            for m in re.finditer(pat, text, re.IGNORECASE):
                entities.append({"name": m.group(1), "type": etype})

        # Monetary amounts
        money_pat = r'\$[\d,]+(?:\.\d{2})?(?:\s*(?:million|billion|thousand|M|B|K))?'
        for m in re.finditer(money_pat, text, re.IGNORECASE):
            entities.append({"name": m.group(), "type": "monetary"})

        # Percentages
        pct_pat = r'(\d+(?:\.\d+)?)%'
        for m in re.finditer(pct_pat, text):
            entities.append({"name": f"{m.group(1)}%", "type": "percentage"})

        # Project / product names (CamelCase or quoted)
        project_pat_quoted = r'"([A-Z][A-Za-z0-9]+(?:\s+[A-Z][A-Za-z0-9]+)*)"'
        for m in re.finditer(project_pat_quoted, text):
            entities.append({"name": m.group(1), "type": "project"})

        project_pat_bare = r'\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)\b'
        for m in re.finditer(project_pat_bare, text):
            name = m.group(1)
            if not any(e["name"] == name and e["type"] == "project" for e in entities):
                entities.append({"name": name, "type": "project"})

        # Numbers (standalone significant digits)
        num_pat = r'\b\d{4,}\b'
        for m in re.finditer(num_pat, text):
            entities.append({"name": m.group(), "type": "number"})

        return entities

    def get_active_entities(self, session_id: str) -> list[dict[str, Any]]:
        return self._entities.get(session_id, [])

    def get_all_sessions(self) -> dict[str, list[dict[str, Any]]]:
        return dict(self._entities)


entity_tracker = EntityTracker()
