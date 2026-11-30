"""Scan endpoints."""
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.algorithms.priority_queue import SEVERITY_RANK
from app.core.url_validation import InvalidInput, parse_github_url, validate_branch
from app.database.session import get_db
from app.models import Dependency, DependencyEdge, Finding, Scan, Vulnerability
from app.schemas.scan import (
    DependencyDetail, DependencyOut, DependencyPage, RelatedPackage,
    ScanCreate, ScanList, ScanOut, ScanSummary,
)
from app.services import scan_service
from app.services.presenters import finding_out, vuln_out

router = APIRouter(tags=["scans"])

SORT_COLUMNS = {
    "name": Dependency.normalized_name,
    "version": Dependency.resolved_version,
    "scope": Dependency.scope,
    "direct": Dependency.is_direct,
}


def scan_to_out(scan: Scan) -> ScanOut:
    repo = scan.repository
    return ScanOut(
        id=scan.id, repository_url=repo.url, owner=repo.owner, name=repo.name,
        branch=scan.branch, config=scan.config, status=scan.status,
        error_message=scan.error_message, ecosystem=scan.ecosystem,
        lockfile_present=scan.lockfile_present, coverage=scan.coverage,
        risk_score=scan.risk_score, created_at=scan.created_at, completed_at=scan.completed_at,
    )


def get_scan_or_404(db: Session, scan_id: int) -> Scan:
    scan = db.get(Scan, scan_id)
    if scan is None:
        raise HTTPException(status_code=404, detail="Scan not found.")
    return scan


def enrich(db: Session, rows: list[Dependency]) -> list[DependencyOut]:
    """Adds vulnerability status and risk level (from stored results) to dependency rows."""
    ids = [r.id for r in rows]
    vuln_counts: dict[int, int] = {}
    worst: dict[int, str] = {}
    if ids:
        vuln_counts = dict(db.execute(
            select(Vulnerability.dependency_id, func.count())
            .where(Vulnerability.dependency_id.in_(ids)).group_by(Vulnerability.dependency_id)
        ).all())
        for dep_id, severity in db.execute(
            select(Finding.dependency_id, Finding.severity).where(Finding.dependency_id.in_(ids))
        ).all():
            if dep_id not in worst or SEVERITY_RANK.get(severity, 4) < SEVERITY_RANK.get(worst[dep_id], 4):
                worst[dep_id] = severity
    out = []
    for r in rows:
        item = DependencyOut.model_validate(r)
        osv_state = (r.extra or {}).get("osv")
        if vuln_counts.get(r.id):
            item.vulnerability_status = "vulnerable"
        elif osv_state == "checked":
            item.vulnerability_status = "none_known"
        elif osv_state == "failed":
            item.vulnerability_status = "check_failed"
        item.risk_level = worst.get(r.id)
        out.append(item)
    return out


@router.post("/scans", response_model=ScanOut, status_code=202)
def create_scan(payload: ScanCreate, background: BackgroundTasks, db: Session = Depends(get_db)):
    try:
        ref = parse_github_url(payload.repository_url)
        branch = validate_branch(payload.branch)
    except InvalidInput as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    if scan_service.count_active_scans(db) >= scan_service.MAX_ACTIVE_SCANS:
        raise HTTPException(status_code=429, detail="Too many scans are running. Try again shortly.")
    scan = scan_service.create_scan(db, ref, payload.config)
    background.add_task(scan_service.run_scan, scan.id, branch)
    return scan_to_out(scan)


@router.get("/scans", response_model=ScanList)
def list_scans(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    total = db.scalar(select(func.count()).select_from(Scan)) or 0
    scans = db.scalars(select(Scan).order_by(Scan.id.desc()).offset(offset).limit(limit)).all()
    return ScanList(items=[scan_to_out(s) for s in scans], total=total)


@router.get("/scans/{scan_id}", response_model=ScanOut)
def get_scan(scan_id: int, db: Session = Depends(get_db)):
    return scan_to_out(get_scan_or_404(db, scan_id))


@router.get("/scans/{scan_id}/summary", response_model=ScanSummary)
def get_summary(scan_id: int, db: Session = Depends(get_db)):
    scan = get_scan_or_404(db, scan_id)

    def count(*conditions) -> int:
        stmt = select(func.count()).select_from(Dependency).where(Dependency.scan_id == scan_id, *conditions)
        return db.scalar(stmt) or 0

    total = count()
    direct = count(Dependency.is_direct.is_(True))
    production = count(Dependency.scope == "production")
    coverage = scan.coverage or {}
    return ScanSummary(
        scan_id=scan.id, status=scan.status, total_dependencies=total, direct=direct,
        transitive=total - direct, production=production, development=total - production,
        resolved_versions=coverage.get("resolved_versions"), lockfile=coverage.get("lockfile"),
        warnings=coverage.get("warnings", []), risk_score=scan.risk_score,
    )


@router.get("/scans/{scan_id}/dependencies", response_model=DependencyPage)
def list_dependencies(
    scan_id: int,
    q: str | None = Query(None, max_length=100),
    direct: bool | None = None,
    scope: Literal["production", "development"] | None = None,
    vulnerable: bool | None = None,
    sort: Literal["name", "version", "scope", "direct"] = "name",
    order: Literal["asc", "desc"] = "asc",
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    get_scan_or_404(db, scan_id)
    conditions = [Dependency.scan_id == scan_id]
    if q:
        conditions.append(Dependency.normalized_name.contains(q.strip().lower(), autoescape=True))
    if direct is not None:
        conditions.append(Dependency.is_direct.is_(direct))
    if scope:
        conditions.append(Dependency.scope == scope)
    if vulnerable is not None:
        vulnerable_ids = select(Vulnerability.dependency_id)
        conditions.append(Dependency.id.in_(vulnerable_ids) if vulnerable else Dependency.id.not_in(vulnerable_ids))

    total = db.scalar(select(func.count()).select_from(Dependency).where(*conditions)) or 0
    column = SORT_COLUMNS[sort]
    ordering = column.desc() if order == "desc" else column.asc()
    rows = db.scalars(
        select(Dependency).where(*conditions)
        .order_by(ordering, Dependency.id)
        .offset((page - 1) * page_size).limit(page_size)
    ).all()
    return DependencyPage(items=enrich(db, list(rows)), total=total, page=page, page_size=page_size)


@router.get("/scans/{scan_id}/dependencies/{package_id}", response_model=DependencyDetail)
def get_dependency(scan_id: int, package_id: int, db: Session = Depends(get_db)):
    get_scan_or_404(db, scan_id)
    dep = db.get(Dependency, package_id)
    if dep is None or dep.scan_id != scan_id:
        raise HTTPException(status_code=404, detail="Dependency not found.")

    parent_rows = db.execute(
        select(DependencyEdge.requested_range, Dependency)
        .join(Dependency, DependencyEdge.parent_id == Dependency.id)
        .where(DependencyEdge.child_id == dep.id)
    ).all()
    child_rows = db.execute(
        select(DependencyEdge.requested_range, Dependency)
        .join(Dependency, DependencyEdge.child_id == Dependency.id)
        .where(DependencyEdge.parent_id == dep.id)
    ).all()

    def related(rows):
        return [
            RelatedPackage(id=d.id, name=d.name, version=d.resolved_version, requested_range=r)
            for r, d in rows
        ]

    vulns = db.scalars(select(Vulnerability).where(Vulnerability.dependency_id == dep.id)).all()
    findings = db.scalars(select(Finding).where(Finding.dependency_id == dep.id)).all()
    base = enrich(db, [dep])[0]
    return DependencyDetail(
        **base.model_dump(),
        required_by_root=dep.is_direct,
        parents=related(parent_rows),
        children=related(child_rows),
        extra=dep.extra,
        vulnerabilities=[vuln_out(v, dep) for v in vulns],
        findings=[finding_out(f, dep) for f in findings],
    )
