from __future__ import annotations

from auth.models import AuthContext, AuthLevel, ABACPolicy


def check_abac(auth: AuthContext, required_level: AuthLevel, doc_tags: dict | None = None) -> bool:
    if auth.level.value >= required_level.value:
        return True
    return False


def filter_chunks_by_auth(chunks: list[dict], auth: AuthContext) -> list[dict]:
    return [
        c for c in chunks
        if auth.level.value >= c.get("auth_level", 0)
    ]
