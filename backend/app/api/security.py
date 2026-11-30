"""Findings, vulnerabilities and dashboard endpoints (all computed from stored scan results)."""
from collections import Counter
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.algorithms.merge_sort import merge_sort
from app.algorithms.priority_queue import SEVERITY_RANK
from app.api.scans import get_scan_or_404
from app.database.session import get_db
from app.models import Dependency, Finding, Vulnerability
from app.schemas.security import FindingPage, VulnPage
from app.services import risk_service
from app.services.presenters import finding_out, vuln_out

router = APIRouter(tags=["security"])
SEVERITIES = ["critical", "high", "medium", "low"]
SUPPLY_CHAIN_CATEGORIES = ("malicious_package", "source", "integrity", "provenance", "license")


def _findings_with_deps(db: Session, scan_id: int):
    return db.execute(
        select(Finding, Dependency)
        .outerjoin(Dependency, Finding.dependency_id == Dependency.id)
        .where(Finding.scan_id == scan_id)
    ).all()


@router.get("/scans/{scan_id}/findings", response_model=FindingPage)
def list_findings(
    scan_id: int,
    severity: Literal["critical", "high", "medium", "low"] | None = None,
    category: str | None = Query(None, max_length=50),
    evidence_type: Literal["confirmed", "heuristic", "missing_evidence"] | None = None,
    direct: bool | None = None,
    scope: Literal["production", "development"] | None = None,
    ecosystem: str | None = Query(None, max_length=30),
    q: str | None = Query(None, max_length=100),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    db: Session = Depends(get_db),
):
    get_scan_or_404(db, scan_id)
    rows = _findings_with_deps(db, scan_id)
    dep_of = {f.id: d for f, d in rows}

    def keep(f: Finding) -> bool:
        dep = dep_of[f.id]
        if category and f.category != category:
            return False
        if evidence_type and (f.evidence or {}).get("evidence_type") != evidence_type:
            return False
        if direct is not None and (dep is None or dep.is_direct != direct):
            return False
        if scope and (dep is None or dep.scope != scope):
            return False
        if ecosystem and (dep is None or dep.ecosystem != ecosystem):
            return False
        if q and (dep is None or q.strip().lower() not in dep.normalized_name):
            return False
        return True

    matching = [f for f, _ in rows if keep(f)]
    counts = Counter(f.severity for f in matching)
    if severity:
        matching = [f for f in matching if f.severity == severity]
    ordered = risk_service.prioritize(matching)          # custom heap: most urgent first
    start = (page - 1) * page_size
    return FindingPage(
        items=[finding_out(f, dep_of[f.id]) for f in ordered[start:start + page_size]],
        total=len(ordered), page=page, page_size=page_size,
        severity_counts={s: counts.get(s, 0) for s in SEVERITIES},
    )


@router.get("/scans/{scan_id}/vulnerabilities", response_model=VulnPage)
def list_vulnerabilities(
    scan_id: int,
    severity: Literal["critical", "high", "medium", "low", "unknown"] | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    db: Session = Depends(get_db),
):
    get_scan_or_404(db, scan_id)
    rows = db.execute(
        select(Vulnerability, Dependency)
        .join(Dependency, Vulnerability.dependency_id == Dependency.id)
        .where(Dependency.scan_id == scan_id)
    ).all()
    if severity:
        rows = [r for r in rows if r[0].severity == severity]
    # Merge sort: severity first, then higher CVSS, then id (stable and deterministic).
    rows = merge_sort(rows, key=lambda r: (SEVERITY_RANK.get(r[0].severity, 4), -(r[0].cvss_score or 0.0), r[0].osv_id))
    start = (page - 1) * page_size
    return VulnPage(
        items=[vuln_out(v, d) for v, d in rows[start:start + page_size]],
        total=len(rows), page=page, page_size=page_size,
    )


@router.get("/scans/{scan_id}/dashboard")
def dashboard(scan_id: int, db: Session = Depends(get_db)):
    scan = get_scan_or_404(db, scan_id)
    deps = list(db.scalars(select(Dependency).where(Dependency.scan_id == scan_id)))
    rows = _findings_with_deps(db, scan_id)
    findings = [f for f, _ in rows]

    severity = Counter(f.severity for f in findings)
    category = Counter(f.category for f in findings)
    evidence = Counter((f.evidence or {}).get("evidence_type", "unknown") for f in findings)

    worst: dict[int, Finding] = {}
    for f in findings:
        if f.dependency_id is None:
            continue
        current = worst.get(f.dependency_id)
        if current is None or (SEVERITY_RANK.get(f.severity, 4), -f.risk_score) < (
            SEVERITY_RANK.get(current.severity, 4), -current.risk_score
        ):
            worst[f.dependency_id] = f
    distribution = Counter(worst[d.id].severity if d.id in worst else "none" for d in deps)
    ranked = merge_sort([(d, worst[d.id]) for d in deps if d.id in worst],
                        key=lambda pair: pair[1].risk_score, reverse=True)[:10]

    direct = sum(1 for d in deps if d.is_direct)
    vulnerable_ids = {f.dependency_id for f in findings if f.category in ("vulnerability", "malicious_package")}
    return {
        "scan_id": scan.id,
        "status": scan.status,
        "risk_score": scan.risk_score,
        "risk_label": risk_service.risk_label(scan.risk_score),
        "risk_formula": risk_service.RISK_FORMULA,
        "totals": {
            "dependencies": len(deps), "direct": direct, "transitive": len(deps) - direct,
            "production": sum(1 for d in deps if d.scope == "production"),
            "development": sum(1 for d in deps if d.scope == "development"),
            "vulnerable_packages": len(vulnerable_ids - {None}),
            "findings": len(findings),
        },
        "severity_counts": {s: severity.get(s, 0) for s in SEVERITIES},
        "category_counts": dict(category),
        "evidence_counts": dict(evidence),
        "outdated": category.get("outdated", 0),
        "deprecated": category.get("deprecated", 0),
        "supply_chain_warnings": sum(category.get(c, 0) for c in SUPPLY_CHAIN_CATEGORIES),
        "dependency_risk_distribution": {k: distribution.get(k, 0) for k in [*SEVERITIES, "none"]},
        "top_risky_packages": [
            {"dependency_id": d.id, "package": d.name, "version": d.resolved_version,
             "severity": f.severity, "risk_score": f.risk_score, "category": f.category}
            for d, f in ranked
        ],
        "security_coverage": (scan.coverage or {}).get("security"),
    }
