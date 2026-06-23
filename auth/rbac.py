from __future__ import annotations

from core.config import settings
from auth.models import AuthLevel, AuthContext

from jose import jwt


async def get_auth_context_from_token(token: str) -> AuthContext | None:
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
        )
        level = AuthLevel(payload.get("level", 0))
        return AuthContext(
            user_id=payload.get("sub", "unknown"),
            level=level,
            roles=payload.get("roles", []),
            department=payload.get("department", ""),
            attributes=payload.get("attributes", {}),
        )
    except jwt.JWTError:
        return None


def create_access_token(auth: AuthContext) -> str:
    return jwt.encode(
        {
            "sub": auth.user_id,
            "level": auth.level.value,
            "roles": auth.roles,
            "department": auth.department,
            "attributes": auth.attributes,
        },
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
