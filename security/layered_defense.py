from __future__ import annotations

import hashlib
import json
import logging
from typing import Any

from auth.models import AuthContext
from core.config import settings
from core.exceptions import JailbreakDetectedError
from monitoring.alerting import webhook_alert
from security.behavioral import behavioral_analyzer
from security.model_guard import model_guard
from security.output_validator import output_validator
from security.rule_engine import rule_engine

logger = logging.getLogger(__name__)


class LayeredDefense:
    async def check_pre_llm(self, query: str, auth: AuthContext, session_id: str) -> None:
        if auth.is_anonymous and settings.jailbreak_rule_enabled:
            raise JailbreakDetectedError(
                message="Anonymous queries not allowed",
                threat_level=1,
                jailbreak_type="anonymous_blocked",
                triggered_defenses=["auth_check"],
            )

        triggered_defenses: list[str] = []
        threat_level = 0
        jailbreak_type = ""

        if settings.jailbreak_rule_enabled:
            rule_score, matched_rules = rule_engine.check(query)
            if matched_rules:
                triggered_defenses.extend([f"rule:{r['rule']}" for r in matched_rules])
                threat_level = max(threat_level, int(rule_score * 10))
                jailbreak_type = matched_rules[0]["rule"]
                logger.info(f"Rule engine triggered: {[r['rule'] for r in matched_rules]} (score={rule_score:.2f})")

        if settings.jailbreak_model_enabled:
            model_score, model_type = await model_guard.check(query)
            if model_score > settings.jailbreak_threshold:
                triggered_defenses.append(f"model:{model_type}")
                threat_level = max(threat_level, int(model_score * 10))
                jailbreak_type = jailbreak_type or model_type
                logger.info(f"Model guard triggered: {model_type} (score={model_score:.2f})")

        if settings.behavioral_enabled:
            behavioral_analyzer.add_to_history(session_id, query)
            behavior_score, matched_actor = behavioral_analyzer.analyze(session_id, query)
            if behavior_score > settings.jailbreak_threshold:
                triggered_defenses.append(f"behavioral:velocity_pop={behavior_score:.2f}")
                threat_level = max(threat_level, int(behavior_score * 10))
                jailbreak_type = jailbreak_type or "behavioral_anomaly"
                logger.info(f"Behavioral analysis triggered: score={behavior_score:.2f}")

        if threat_level >= int(settings.jailbreak_threshold * 10):
            await webhook_alert.alert_jailbreak(session_id, threat_level, jailbreak_type, triggered_defenses)
            raise JailbreakDetectedError(
                message="Query blocked by layered security defense",
                threat_level=threat_level,
                jailbreak_type=jailbreak_type,
                triggered_defenses=triggered_defenses,
            )

    async def validate_output(self, query: str, response: str, auth: AuthContext) -> tuple[bool, str]:
        triggered_defenses: list[str] = []
        threat_level = 0
        is_safe = True
        cleaned = response

        if settings.output_validation_enabled:
            is_safe, cleaned, flags = await output_validator.validate(query, response)
            if flags:
                triggered_defenses.extend(flags)
                threat_level = max(threat_level, 3)
                logger.info(f"Output validation flags: {flags}")

        if "I don't know" in response:
            confidence_check = self._check_confidence(response)
            if confidence_check < 0.6:
                cleaned = "I don't know."

        return is_safe, cleaned

    def _check_confidence(self, response: str) -> float:
        hedge_words = {"maybe", "perhaps", "might", "could", "possibly", "i think", "i believe", "not sure"}
        response_lower = response.lower()
        hedge_count = sum(1 for w in hedge_words if w in response_lower)
        total_sentences = max(len(response.split(". ")), 1)
        return 1.0 - (hedge_count / total_sentences * 0.5)


layered_defense = LayeredDefense()
