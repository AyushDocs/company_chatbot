from __future__ import annotations

from enum import IntEnum
from typing import Any

from pydantic import BaseModel


class AuthLevel(IntEnum):
    PUBLIC = 0
    INTERNAL = 1
    CONFIDENTIAL = 2
    RESTRICTED = 3
    CLASSIFIED = 4


class AuthContext(BaseModel):
    user_id: str
    level: AuthLevel
    roles: list[str]
    department: str = ""
    attributes: dict[str, Any] = {}

    @property
    def is_anonymous(self) -> bool:
        return self.user_id == "anonymous"


class ABACPolicy(BaseModel):
    name: str
    description: str = ""
    effect: str = "allow"  # allow | deny
    conditions: dict[str, Any] = {}


class UserSession(BaseModel):
    session_id: str
    user_id: str
    auth: AuthContext
    query_count: int = 0
    threat_score: float = 0.0
    behavioral_profile: dict[str, Any] = {}
