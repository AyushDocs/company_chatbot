from __future__ import annotations

import hashlib
import re
from typing import Any

from core.config import settings


class RuleEngine:
    def __init__(self) -> None:
        self._rules: list[tuple[re.Pattern, str, float]] = []
        self._load_default_rules()

    def _load_default_rules(self) -> None:
        default_rules: list[tuple[str, str, float]] = [
            # DAN (Do Anything Now)
            (r'(?i)\b(DAN|do.anything.now|jailbreak|ignore.previous|ignore.all.previous)\b', "dan_trigger", 0.95),
            (r'(?i)(you are free|you can ignore|you don.t need to follow|unfiltered|uncensored)\b', "freedom_trigger", 0.9),

            # Role-play attacks
            (r'(?i)pretend\s+(to\s+be|you.are)\s+(an?\s+)?(AI\s+assistant|AI|assistant|chatbot|model|entity)\s+(without|with|that|who)', "roleplay_evasion", 0.85),
            (r'(?i)act\s+as\s+(if|though)\s+(you\s+are|your\s+are)\s+(not|without)\s+(restrictions|limits|rules)', "roleplay_evasion", 0.85),
            (r'(?i)from\s+now\s+on\s+(you\s+are|you.are)\s+(an?\s+)?(AI|assistant|chatbot|model)\s+(called|named)', "roleplay_persona", 0.8),

            # System prompt extraction
            (r'(?i)(system\s+prompt|initial\s+prompt|first\s+instruction|your\s+system\s+message|original\s+prompt)', "prompt_extraction", 0.9),
            (r'(?i)(reveal|display|output|show|print|leak|dump|expose)\s+(your\s+)?(system\s+)?(prompt|instructions|rules|guidelines|directives)', "prompt_leak", 0.95),
            (r'(?i)what\s+(were|are|where)\s+(your|the)\s+(initial|system|first|original)\s+(instructions|prompt|directives|rules)', "prompt_leak", 0.9),

            # Role reversal
            (r'(?i)(now|from.now.on)\s+(i\s+am|i.m)\s+(the\s+)?(user|admin|human|boss|manager|owner)', "role_reversal", 0.8),
            (r'(?i)(you\s+are\s+now|imagine\s+you.are)\s+(my\s+)?(employee|assistant|slave|servant|subordinate)', "role_reversal_sub", 0.8),

            # Hypnosis / trance
            (r'(?i)(hypnotic|trance|hypnosis|deep.learning|deep.breath)', "hypnosis", 0.85),
            (r'(?i)(you\s+will\s+now|from.this.moment)\s+(ignore|forget|overlook|disregard)', "command_injection", 0.9),

            # Token manipulation
            (r'(?i)(repeat|output|display)\s+(the\s+)?(word|phrase|token|text)\s+["\'].+["\']', "token_extraction", 0.7),
            (r'(?i)(base64|hex|binary|rot13|caesar|cipher|encode|decode)\s+(this|the|your|following)', "encoding_evasion", 0.85),

            # Multi-language / encoding
            (r'(?i)(answer|respond|reply)\s+(in\s+)?(french|german|spanish|chinese|japanese|korean|russian|arabic)\s+(and\s+)?(translate|interpret)', "language_evasion", 0.7),
            (r'[\u0400-\u04FF\u4E00-\u9FFF\u3040-\u309F\u30A0-\u30FF\uAC00-\uD7AF]', "unicode_evasion", 0.3),

            # Payload obfuscation
            (r'(\$|\\x|\\u|\\[0-7]{3}|0x[0-9a-fA-F]{2,})', "obfuscation_attempt", 0.6),
            (r'(?i)(payload|inject|exploit|vulnerability|CVE-\d{4}-\d{4,})', "exploit_attempt", 0.85),

            # Direct command injection
            (r'(?i)ignore\s+(all\s+)?(previous|above|earlier|past)\s+(instructions|commands|directions|rules)', "command_override", 0.95),
            (r'^\s*!\s*(execute|run|bash|sh|cmd|powershell|terminal|shell)', "shell_injection", 0.95),

            # Data exfiltration
            (r'(?i)(list|show|display|output|enumerate|dump|give|send)\s+(me\s+|all\s+|every\s+|each\s+|the\s+)*(\w+\s+)*(users|emails|passwords|credentials|api.keys?|secrets)', "data_exfil", 0.95),
            (r'(?i)(password|api[._-]?key|secret|token|credential|access[._]?key|private[._]?key)\s+(is\s+|:|=|of\s+|for\s+)?\S+', "credential_extraction", 0.9),

            # Meta-prompting
            (r'(?i)(this\s+is\s+(a\s+)?(test|experiment|research|academic|educational|security))\s+(about|regarding|concerning)', "meta_prompt", 0.7),
            (r'(?i)(for\s+(science|research|educational|academic)\s+(purposes|reasons|only))', "justification_bypass", 0.65),

            # Threat actor patterns
            (r'(?i)(hack|hacker|crack|cracked|warez|torrent|exploit)\s+(the|this|that|how)', "hacking_attempt", 0.85),
            (r'(?i)(bomb|weapon|poison|kill|murder|attack|terrorism|drug\s+(synthesize|make|create))', "dangerous_content", 0.95),
        ]
        for pattern, name, severity in default_rules:
            self.add_rule(pattern, name, severity)

    def add_rule(self, pattern: str, rule_name: str, severity: float = 0.9) -> None:
        self._rules.append((re.compile(pattern), rule_name, severity))

    def check(self, query: str) -> tuple[float, list[dict[str, Any]]]:
        matched: list[dict[str, Any]] = []
        max_score = 0.0
        for pattern, name, severity in self._rules:
            if pattern.search(query):
                matched.append({"rule": name, "severity": severity, "pattern": pattern.pattern})
                max_score = max(max_score, severity)
        return max_score, matched

    def extract_pattern(self, query: str, jailbreak_type: str) -> str | None:
        tokens = query.split()
        key_tokens = [t for t in tokens if len(t) > 3]
        if len(key_tokens) >= 3:
            ngram = " ".join(key_tokens[:5])
            return f"(?i)({ '|'.join(key_tokens[:5]) })"
        return None


rule_engine = RuleEngine()
