import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.exceptions import AppException

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title=settings.APP_NAME, version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_URL],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Global exception handlers
# ---------------------------------------------------------------------------
@app.exception_handler(AppException)
async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
    logger.warning("AppException: %s (%s)", exc.message, exc.code)
    return JSONResponse(
        status_code=exc.status_code,
        content={"code": exc.code, "detail": exc.message},
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.error("Unhandled exception on %s: %s", request.url.path, exc, exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"code": "INTERNAL_ERROR", "detail": "An unexpected error occurred"},
    )


# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------
from app.routers import agencies, ai, ai_onboarding, audits, auth, clients, gbp, notifications, onboarding, reviews  # noqa: E402

app.include_router(auth.router, prefix="/api/v1")
app.include_router(agencies.router, prefix="/api/v1")
app.include_router(clients.router, prefix="/api/v1")
app.include_router(onboarding.router, prefix="/api/v1")
app.include_router(gbp.router, prefix="/api/v1")
app.include_router(ai.router, prefix="/api/v1")
app.include_router(ai_onboarding.router, prefix="/api/v1")
app.include_router(notifications.router, prefix="/api/v1")
app.include_router(audits.router, prefix="/api/v1")
app.include_router(audits.ai_audits_router, prefix="/api/v1")
app.include_router(reviews.router, prefix="/api/v1")
app.include_router(reviews.ai_router, prefix="/api/v1")


@app.get("/health")
async def health():
    return {"status": "ok"}
