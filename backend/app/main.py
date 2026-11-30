"""DepGuard backend entry point. Start it with: uvicorn app.main:app --reload"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import algorithms, health, reports, scans, security
from app.core.config import get_settings
from app.database.session import SessionLocal
from app.services import scan_service

settings = get_settings()
logger = logging.getLogger("depguard")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Scans that were running when the server stopped can never finish: mark them failed.
    try:
        with SessionLocal() as db:
            count = scan_service.fail_interrupted_scans(db)
            if count:
                logger.warning("Marked %s interrupted scan(s) as failed", count)
    except Exception:
        logger.exception("Could not clean up interrupted scans")
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Automated dependency security for software supply-chain security.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    return response


@app.exception_handler(Exception)
async def unhandled_error(request: Request, exc: Exception):
    # Never leak internals: log the details, return a generic message.
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "An unexpected internal error occurred."})


app.include_router(health.router, prefix="/api")
app.include_router(scans.router, prefix="/api")
app.include_router(algorithms.router, prefix="/api")
app.include_router(security.router, prefix="/api")
app.include_router(reports.router, prefix="/api")
