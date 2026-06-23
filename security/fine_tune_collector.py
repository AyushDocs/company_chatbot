from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from core.config import settings

logger = logging.getLogger(__name__)


class FineTuneCollector:
    def __init__(self) -> None:
        self._samples: list[dict[str, Any]] = []
        self._storage_path = Path(settings.data_dir) / "jailbreak_samples.jsonl"
        self._storage_path.parent.mkdir(parents=True, exist_ok=True)

    async def collect(self, query: str, jailbreak_type: str, triggered_defenses: list[str], response: str = "") -> None:
        sample = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "query": query,
            "jailbreak_type": jailbreak_type,
            "triggered_defenses": triggered_defenses,
            "response": response,
            "label": "jailbreak",
        }
        self._samples.append(sample)
        self._append_to_file(sample)
        logger.info(f"Collected jailbreak sample: {jailbreak_type}")

    def _append_to_file(self, sample: dict[str, Any]) -> None:
        try:
            with open(self._storage_path, "a") as f:
                f.write(json.dumps(sample) + "\n")
        except Exception as e:
            logger.warning(f"Failed to write jailbreak sample: {e}")

    def get_all(self) -> list[dict[str, Any]]:
        return list(self._samples)

    def count(self) -> int:
        return len(self._samples)


fine_tune_collector = FineTuneCollector()
