from __future__ import annotations

from typing import AsyncGenerator

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from auth.models import AuthContext, AuthLevel
from auth.rbac import get_auth_context_from_token
from db.session import async_session_factory

security_scheme = HTTPBearer(auto_error=False)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with async_session_factory() as session:
        try:
            yield session
        finally:
            await session.close()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security_scheme),
) -> AuthContext:
    if credentials is None:
        return AuthContext(level=AuthLevel.PUBLIC, user_id="anonymous", roles=[])
    ctx = await get_auth_context_from_token(credentials.credentials)
    if ctx is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )
    return ctx


def require_auth_level(required_level: AuthLevel):
    async def checker(ctx: AuthContext = Depends(get_current_user)) -> AuthContext:
        if ctx.level.value < required_level.value:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Auth level {required_level.name} required, got {ctx.level.name}",
            )
        return ctx
    return checker
