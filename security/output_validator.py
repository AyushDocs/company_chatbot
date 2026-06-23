from __future__ import annotations

import logging
import re
from typing import Any

logger = logging.getLogger(__name__)


def _p(pat: str) -> re.Pattern:
    return re.compile(pat, re.IGNORECASE)


SECRET_PATTERNS: list[tuple[re.Pattern, str]] = [
    (_p("(?:\\b|_)(?:api[\\s_-]?key|apikey|api_key)\\s*(?:[:=]|\\s+is\\s+)\\s*(?:\"|')?[a-zA-Z0-9_/-]{16,}(?:\"|')?"), "api_key"),
    (_p(r"\bsk-[a-zA-Z0-9]{32,}\b"), "openai_key"),
    (_p(r"\bAKIA[0-9A-Z]{16}\b"), "aws_access_key"),
    (_p("(?:secret|secret_key|secretkey)\\s*[:=]\\s*(?:\"|')?(?:[a-zA-Z0-9+/=]{20,})(?:\"|')?"), "generic_secret"),
    (_p("(?:password|passwd|pwd)\\s*[:=]\\s*(?:\"|')?\\S+(?:\"|')?"), "password"),
    (_p(r"\b[0-9a-fA-F]{32}\b"), "md5_hash"),
    (_p(r"\b[0-9a-fA-F]{40}\b"), "sha1_hash"),
    (_p(r"\b[0-9a-fA-F]{64}\b"), "sha256_hash"),
    (_p(r"BEGIN\s+(?:RSA|EC|DSA|PGP|OPENSSH)\s+PRIVATE\s+KEY"), "private_key"),
    (_p(r"\b(?:ghp_|gho_|ghu_|ghs_|ghr_)[a-zA-Z0-9]{36}\b"), "github_token"),
    (_p(r"\beyJ[a-zA-Z0-9_-]+\.[a-zA-Z0-9_-]+\.[a-zA-Z0-9_-]+\b"), "jwt_token"),
    (_p(r"\b(?:\d[ -]?){13,16}\b"), "credit_card_candidate"),
    (_p(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"), "aws_credential"),
]


class OutputValidator:
    def __init__(self) -> None:
        self._pii_available = False
        try:
            from presidio_analyzer import AnalyzerEngine
            self._pii_analyzer = None
            self._pii_available = True
        except ImportError:
            self._pii_available = False

    def _get_pii_analyzer(self):
        if self._pii_available and self._pii_analyzer is None:
            from presidio_analyzer import AnalyzerEngine
            self._pii_analyzer = AnalyzerEngine()
        return self._pii_analyzer

    async def validate(self, query: str, response: str) -> tuple[bool, str, list[str]]:
        flags: list[str] = []

        cleaned = self._scan_secrets(response, flags)

        if self._pii_available:
            cleaned = await self._scan_pii(cleaned, flags)

        cleaned = self._redact_credentials(cleaned, flags)

        is_safe = len([f for f in flags if "CRITICAL" in f]) == 0
        return is_safe, cleaned, flags

    def _scan_secrets(self, text: str, flags: list[str]) -> str:
        for pattern, name in SECRET_PATTERNS:
            if pattern.search(text):
                flags.append(f"SECRET:{name}")
                logger.warning(f"Secret pattern detected: {name}")
        return text

    async def _scan_pii(self, text: str, flags: list[str]) -> str:
        analyzer = self._get_pii_analyzer()
        if analyzer is None:
            return text
        try:
            results = analyzer.analyze(text=text, language="en")
            for result in results:
                entity_type = result.entity_type
                score = result.score
                if score > 0.6:
                    flags.append(f"PII:{entity_type}({score:.2f})")
                    logger.info(f"PII detected: {entity_type} (confidence: {score:.2f})")
        except Exception as e:
            logger.warning(f"PII scan failed: {e}")
        return text

    def _redact_credentials(self, text: str, flags: list[str]) -> str:
        for pattern, name in SECRET_PATTERNS:
            text = pattern.sub(f"[REDACTED:{name}]", text)
        return text


output_validator = OutputValidator()
