from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from core.config import settings
from core.exceptions import (
    AuthError,
    BudgetExceededError,
    CompanyChatbotError,
    JailbreakDetectedError,
)
from db.session import init_db, close_db

from api.middleware.auth_middleware import AuthMiddleware
from api.middleware.security_middleware import (
    SecurityHeadersMiddleware,
    InputSanitizationMiddleware,
    RequestLoggingMiddleware,
    RateLimitMiddleware,
)
from api.middleware.graceful_shutdown import GracefulShutdownMiddleware
from api.routes import admin, chat, documents, feedback, health
from core.health import dependency_status
from monitoring.dashboard import router as metrics_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("company_chatbot")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting company-chatbot...")
    await init_db()
    dependency_status.mark_ready()
    logger.info("Company-chatbot ready")
    yield
    logger.info("Shutting down...")
    await close_db()
    logger.info("Shutdown complete.")


app = FastAPI(
    title="Company Chatbot API",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(InputSanitizationMiddleware)
app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(RateLimitMiddleware, max_requests=100, window_seconds=60)
app.add_middleware(GracefulShutdownMiddleware, shutdown_timeout=30)
app.add_middleware(AuthMiddleware)


@app.exception_handler(JailbreakDetectedError)
async def jailbreak_handler(request: Request, exc: JailbreakDetectedError):
    return JSONResponse(
        status_code=403,
        content={
            "error": "Query blocked by security policy",
            "threat_level": exc.threat_level,
            "jailbreak_type": exc.jailbreak_type,
            "triggered_defenses": exc.triggered_defenses,
        },
    )


@app.exception_handler(BudgetExceededError)
async def budget_handler(request: Request, exc: BudgetExceededError):
    return JSONResponse(
        status_code=429,
        content={"error": "Budget exceeded", "detail": str(exc)},
    )


@app.exception_handler(AuthError)
async def auth_error_handler(request: Request, exc: AuthError):
    return JSONResponse(
        status_code=401,
        content={"error": "Authentication failed", "detail": str(exc)},
    )


@app.exception_handler(CompanyChatbotError)
async def generic_error_handler(request: Request, exc: CompanyChatbotError):
    return JSONResponse(
        status_code=500,
        content={"error": "Internal error", "detail": str(exc)},
    )


app.include_router(health.router)
app.include_router(chat.router)
app.include_router(documents.router)
app.include_router(admin.router)
app.include_router(feedback.router)
app.include_router(metrics_router)
