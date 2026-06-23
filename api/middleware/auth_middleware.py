from __future__ import annotations

from fastapi import Request, HTTPException, status
from starlette.middleware.base import BaseHTTPMiddleware

from auth.models import AuthLevel, AuthContext
from auth.rbac import get_auth_context_from_token


PUBLIC_PATHS = {"/health", "/docs", "/openapi.json", "/redoc"}


class AuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if request.url.path in PUBLIC_PATHS:
            request.state.auth = AuthContext(
                user_id="anonymous",
                level=AuthLevel.PUBLIC,
                roles=[],
            )
            return await call_next(request)

        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:]
            ctx = await get_auth_context_from_token(token)
            if ctx is None:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid token",
                )
            request.state.auth = ctx
        else:
            request.state.auth = AuthContext(
                user_id="anonymous",
                level=AuthLevel.PUBLIC,
                roles=[],
            )

        return await call_next(request)
