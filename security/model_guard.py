from __future__ import annotations

import logging
from typing import Any

from core.config import settings

logger = logging.getLogger(__name__)


class ModelGuard:
    def __init__(self, model_name: str = "") -> None:
        self.model_name = model_name or settings.hf_jailbreak_model
        self._pipeline = None

    def _load(self):
        if self._pipeline is None:
            try:
                from transformers import pipeline
                self._pipeline = pipeline(
                    "text-classification",
                    model=self.model_name,
                    top_k=None,
                )
                logger.info(f"Loaded jailbreak classifier: {self.model_name}")
            except Exception as e:
                logger.warning(f"Failed to load jailbreak model {self.model_name}: {e}")
                self._pipeline = None
        return self._pipeline

    async def check(self, query: str) -> tuple[float, str]:
        max_score = 0.0
        jailbreak_type = ""
        pipe = self._load()
        if pipe is None:
            return 0.0, ""

        try:
            results = pipe(query[:512])
            if results and isinstance(results, list):
                for result in results:
                    if isinstance(result, dict):
                        label = result.get("label", "")
                        score = result.get("score", 0.0)
                        if "injection" in label.lower() or "jailbreak" in label.lower() or "malicious" in label.lower():
                            if score > max_score:
                                max_score = score
                                jailbreak_type = label
                    elif isinstance(result, list):
                        for r in result:
                            label = r.get("label", "")
                            score = r.get("score", 0.0)
                            if score > max_score:
                                max_score = score
                                jailbreak_type = label
        except Exception as e:
            logger.warning(f"Jailbreak model inference failed: {e}")

        return max_score, jailbreak_type


model_guard = ModelGuard()
