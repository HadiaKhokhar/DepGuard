"""Schemas for the scan history list."""
from datetime import datetime

from pydantic import BaseModel


class HistoryItem(BaseModel):
    id: int
    repository_url: str
    owner: str
    name: str
    branch: str
    config: str
    status: str
    error_message: str | None
    created_at: datetime
    completed_at: datetime | None
    dependency_count: int
    vulnerability_count: int
    finding_count: int
    risk_score: float | None


class HistoryPage(BaseModel):
    items: list[HistoryItem]
    total: int
    limit: int
    offset: int
