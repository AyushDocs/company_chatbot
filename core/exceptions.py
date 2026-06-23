from __future__ import annotations


class CompanyChatbotError(Exception):
    """Base exception for all application errors."""
    ...


class AuthError(CompanyChatbotError):
    """Authentication or authorization failure."""
    ...


class BudgetExceededError(CompanyChatbotError):
    """User has exceeded their budget."""
    ...


class JailbreakDetectedError(CompanyChatbotError):
    """Query blocked by jailbreak detection."""
    def __init__(self, message: str, threat_level: int, jailbreak_type: str, triggered_defenses: list[str]) -> None:
        self.threat_level = threat_level
        self.jailbreak_type = jailbreak_type
        self.triggered_defenses = triggered_defenses
        super().__init__(message)


class InsufficientKnowledgeError(CompanyChatbotError):
    """The system does not have sufficient information to answer."""
    ...


class DocumentNotFoundError(CompanyChatbotError):
    """Requested document not found."""
    ...


class ChunkNotFoundError(CompanyChatbotError):
    """Requested chunk not found."""
    ...


class BlockchainError(CompanyChatbotError):
    """Blockchain interaction failed."""
    ...
