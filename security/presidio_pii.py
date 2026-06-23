from __future__ import annotations

from typing import Any


class PIIAnalyzer:
    def __init__(self) -> None:
        self._analyzer = None
        self._available = False
        try:
            from presidio_analyzer import AnalyzerEngine
            self._available = True
        except ImportError:
            pass

    def _load(self):
        if self._available and self._analyzer is None:
            from presidio_analyzer import AnalyzerEngine
            self._analyzer = AnalyzerEngine()
        return self._analyzer

    async def scan(self, text: str) -> list[dict[str, Any]]:
        analyzer = self._load()
        if analyzer is None:
            return []
        try:
            results = analyzer.analyze(text=text, language="en")
            return [
                {
                    "entity_type": r.entity_type,
                    "score": r.score,
                    "start": r.start,
                    "end": r.end,
                }
                for r in results
                if r.score > 0.5
            ]
        except Exception:
            return []


pii_analyzer = PIIAnalyzer()
