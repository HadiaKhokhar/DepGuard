"""Pydantic schemas: what the API accepts and returns."""
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.security import FindingOut, VulnOut


class ScanCreate(BaseModel):
    repository_url: str = Field(min_length=1, max_length=300)
    branch: str | None = Field(default=None, max_length=200)
    config: Literal["quick", "full", "audit"] = "quick"


class ScanOut(BaseModel):
    id: int
    repository_url: str
    owner: str
    name: str
    branch: str
    config: str
    status: str
    error_message: str | None
    ecosystem: str | None
    lockfile_present: bool | None
    coverage: dict[str, Any] | None
    risk_score: float | None
    created_at: datetime
    completed_at: datetime | None


class ScanList(BaseModel):
    items: list[ScanOut]
    total: int


class ScanSummary(BaseModel):
    scan_id: int
    status: str
    total_dependencies: int
    direct: int
    transitive: int
    production: int
    development: int
    resolved_versions: bool | None
    lockfile: str | None
    warnings: list[str]
    risk_score: float | None = None


class DependencyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    package_key: str
    name: str
    resolved_version: str | None
    requested_version: str | None
    is_direct: bool
    scope: str
    ecosystem: str
    source: str | None
    integrity: str | None
    license: str | None
    latest_version: str | None = None
    is_deprecated: bool | None = None
    # vulnerable | none_known | check_failed | not_checked
    vulnerability_status: str = "not_checked"
    risk_level: str | None = None


class DependencyPage(BaseModel):
    items: list[DependencyOut]
    total: int
    page: int
    page_size: int


class RelatedPackage(BaseModel):
    id: int
    name: str
    version: str | None
    requested_range: str | None


class DependencyDetail(DependencyOut):
    required_by_root: bool
    parents: list[RelatedPackage]
    children: list[RelatedPackage]
    extra: dict[str, Any] | None = None
    vulnerabilities: list[VulnOut] = []
    findings: list[FindingOut] = []
