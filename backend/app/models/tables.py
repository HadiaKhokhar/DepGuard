"""All DepGuard database tables (SQLAlchemy 2.0 declarative style)."""
from datetime import datetime

from sqlalchemy import (
    JSON, Boolean, DateTime, Float, ForeignKey, Index, String, Text,
    UniqueConstraint, func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


class Repository(Base):
    __tablename__ = "repositories"
    __table_args__ = (UniqueConstraint("owner", "name", name="uq_repo_owner_name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    owner: Mapped[str] = mapped_column(String(100))
    name: Mapped[str] = mapped_column(String(100))
    url: Mapped[str] = mapped_column(String(300))
    default_branch: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    scans: Mapped[list["Scan"]] = relationship(back_populates="repository")


class Scan(Base):
    __tablename__ = "scans"

    id: Mapped[int] = mapped_column(primary_key=True)
    repository_id: Mapped[int] = mapped_column(ForeignKey("repositories.id"), index=True)
    branch: Mapped[str] = mapped_column(String(200))
    config: Mapped[str] = mapped_column(String(30), default="quick")  # quick | full | audit
    status: Mapped[str] = mapped_column(String(30), default="pending", index=True)
    error_message: Mapped[str | None] = mapped_column(Text)
    ecosystem: Mapped[str | None] = mapped_column(String(30))
    lockfile_present: Mapped[bool | None] = mapped_column(Boolean)
    coverage: Mapped[dict | None] = mapped_column(JSON)  # files found, unsupported files, limits hit
    risk_score: Mapped[float | None] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    repository: Mapped[Repository] = relationship(back_populates="scans")
    dependencies: Mapped[list["Dependency"]] = relationship(
        back_populates="scan", cascade="all, delete-orphan"
    )
    findings: Mapped[list["Finding"]] = relationship(
        back_populates="scan", cascade="all, delete-orphan"
    )
    reports: Mapped[list["ScanReport"]] = relationship(
        back_populates="scan", cascade="all, delete-orphan"
    )


class Dependency(Base):
    __tablename__ = "dependencies"
    __table_args__ = (
        UniqueConstraint("scan_id", "package_key", name="uq_dep_scan_key"),
        Index("ix_dep_scan_name", "scan_id", "normalized_name"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    scan_id: Mapped[int] = mapped_column(ForeignKey("scans.id", ondelete="CASCADE"))
    package_key: Mapped[str] = mapped_column(String(300))  # "name@resolved_version"
    name: Mapped[str] = mapped_column(String(214))
    normalized_name: Mapped[str] = mapped_column(String(214))
    ecosystem: Mapped[str] = mapped_column(String(30), default="npm")
    requested_version: Mapped[str | None] = mapped_column(String(200))
    resolved_version: Mapped[str | None] = mapped_column(String(100))
    is_direct: Mapped[bool] = mapped_column(Boolean, default=False)
    scope: Mapped[str] = mapped_column(String(20), default="production")  # production | development
    source: Mapped[str | None] = mapped_column(String(500))  # registry/tarball URL
    integrity: Mapped[str | None] = mapped_column(String(300))
    license: Mapped[str | None] = mapped_column(String(200))
    latest_version: Mapped[str | None] = mapped_column(String(100))
    is_deprecated: Mapped[bool | None] = mapped_column(Boolean)
    extra: Mapped[dict | None] = mapped_column(JSON)

    scan: Mapped[Scan] = relationship(back_populates="dependencies")
    vulnerabilities: Mapped[list["Vulnerability"]] = relationship(
        back_populates="dependency", cascade="all, delete-orphan"
    )


class DependencyEdge(Base):
    __tablename__ = "dependency_edges"

    id: Mapped[int] = mapped_column(primary_key=True)
    scan_id: Mapped[int] = mapped_column(ForeignKey("scans.id", ondelete="CASCADE"), index=True)
    # NULL parent means "the project root depends on child".
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("dependencies.id", ondelete="CASCADE"))
    child_id: Mapped[int] = mapped_column(ForeignKey("dependencies.id", ondelete="CASCADE"))
    requested_range: Mapped[str | None] = mapped_column(String(200))


class Vulnerability(Base):
    __tablename__ = "vulnerabilities"
    __table_args__ = (UniqueConstraint("dependency_id", "osv_id", name="uq_vuln_dep_osv"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    dependency_id: Mapped[int] = mapped_column(ForeignKey("dependencies.id", ondelete="CASCADE"), index=True)
    osv_id: Mapped[str] = mapped_column(String(100))
    cve_id: Mapped[str | None] = mapped_column(String(50))
    summary: Mapped[str | None] = mapped_column(Text)
    details: Mapped[str | None] = mapped_column(Text)
    severity: Mapped[str] = mapped_column(String(20), default="unknown")
    cvss_score: Mapped[float | None] = mapped_column(Float)
    fixed_version: Mapped[str | None] = mapped_column(String(100))
    affected: Mapped[dict | list | None] = mapped_column(JSON)
    references: Mapped[list | None] = mapped_column(JSON)
    is_malicious: Mapped[bool] = mapped_column(Boolean, default=False)
    published: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    modified: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    dependency: Mapped[Dependency] = relationship(back_populates="vulnerabilities")


class Finding(Base):
    __tablename__ = "findings"

    id: Mapped[int] = mapped_column(primary_key=True)
    scan_id: Mapped[int] = mapped_column(ForeignKey("scans.id", ondelete="CASCADE"), index=True)
    dependency_id: Mapped[int | None] = mapped_column(ForeignKey("dependencies.id", ondelete="SET NULL"))
    category: Mapped[str] = mapped_column(String(50), index=True)
    severity: Mapped[str] = mapped_column(String(20), index=True)
    risk_score: Mapped[float] = mapped_column(Float, default=0)
    confidence: Mapped[str] = mapped_column(String(20), default="medium")  # confirmed | high | medium | low
    is_confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    evidence: Mapped[dict | None] = mapped_column(JSON)
    explanation: Mapped[str | None] = mapped_column(Text)
    remediation: Mapped[str | None] = mapped_column(Text)
    fix_available: Mapped[bool | None] = mapped_column(Boolean)

    scan: Mapped[Scan] = relationship(back_populates="findings")


class ScanReport(Base):
    __tablename__ = "scan_reports"

    id: Mapped[int] = mapped_column(primary_key=True)
    scan_id: Mapped[int] = mapped_column(ForeignKey("scans.id", ondelete="CASCADE"), index=True)
    format: Mapped[str] = mapped_column(String(10))  # json | pdf
    content: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    scan: Mapped[Scan] = relationship(back_populates="reports")
