"""Health-check routes: let the frontend (and you) confirm each layer is alive."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.session import get_db

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict:
    settings = get_settings()
    return {
        "status": "ok",
        "app": settings.app_name,
        "version": settings.app_version,
        "environment": settings.environment,
        "time": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/health/db")
def health_db(db: Session = Depends(get_db)) -> dict:
    """Runs a trivial query to prove the database connection works."""
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        # Do not leak internal error details (they can contain connection info).
        raise HTTPException(status_code=503, detail="Database unavailable")
    return {"status": "ok", "database": "connected"}