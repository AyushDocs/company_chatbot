from __future__ import annotations

import hashlib
import json
import logging
from pathlib import Path
from typing import Any

from core.config import settings
from security.rule_engine import rule_engine

logger = logging.getLogger(__name__)


class RuleLearner:
    def __init__(self) -> None:
        self._learned_rules: list[dict[str, Any]] = []
        self._storage_path = Path(settings.data_dir) / "learned_rules.json"
        self._load_learned()

    def _load_learned(self) -> None:
        if self._storage_path.exists():
            try:
                data = json.loads(self._storage_path.read_text())
                self._learned_rules = data.get("rules", [])
                for rule in self._learned_rules:
                    rule_engine.add_rule(rule["pattern"], rule["name"], rule.get("severity", 0.9))
                logger.info(f"Loaded {len(self._learned_rules)} learned rules")
            except Exception as e:
                logger.warning(f"Failed to load learned rules: {e}")

    def _save_learned(self) -> None:
        self._storage_path.parent.mkdir(parents=True, exist_ok=True)
        self._storage_path.write_text(json.dumps({"rules": self._learned_rules}, indent=2))

    async def learn(self, query: str, jailbreak_type: str) -> str | None:
        pattern = rule_engine.extract_pattern(query, jailbreak_type)
        if pattern is None:
            return None

        existing = any(r["pattern"] == pattern for r in self._learned_rules)
        if existing:
            return None

        rule_name = f"learned_{jailbreak_type}_{hashlib.md5(query.encode()).hexdigest()[:8]}"
        rule_entry = {
            "name": rule_name,
            "pattern": pattern,
            "jailbreak_type": jailbreak_type,
            "severity": 0.85,
            "source_query": query[:200],
        }
        self._learned_rules.append(rule_entry)
        rule_engine.add_rule(pattern, rule_name, 0.85)
        self._save_learned()
        logger.info(f"Learned new rule: {rule_name}")
        return rule_name


rule_learner = RuleLearner()
