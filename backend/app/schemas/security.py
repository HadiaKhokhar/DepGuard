"""Schemas for vulnerabilities and findings."""
from datetime import datetime
from typing import Any

from pydantic import BaseModel


class VulnOut(BaseModel):
    id: int
    dependency_id: int
    package: str
    version: str | None
    is_direct: bool
    scope: str
    osv_id: str
    cve_id: str | None
    summary: str | None
    severity: str
    cvss_score: float | None
    fixed_version: str | None
    references: list[Any] | None
    is_malicious: bool
    published: datetime | None
    modified: datetime | None


class VulnPage(BaseModel):
    items: list[VulnOut]
    total: int
    page: int
    page_size: int


class FindingOut(BaseModel):
    id: int
    dependency_id: int | None
    package: str | None
    version: str | None
    is_direct: bool | None
    scope: str | None
    category: str
    subtype: str | None
    severity: str
    risk_score: float
    confidence: str
    is_confirmed: bool
    evidence_type: str | None
    title: str | None
    explanation: str | None
    remediation: str | None
    fix_available: bool | None
    evidence: dict[str, Any]


class FindingPage(BaseModel):
    items: list[FindingOut]
    total: int
    page: int
    page_size: int
    severity_counts: dict[str, int]
