"""Scan history, report downloads and scan deletion."""
import json
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.scans import get_scan_or_404
from app.database.session import get_db
from app.models import Dependency, Finding, Scan, ScanReport, Vulnerability
from app.schemas.reports import HistoryItem, HistoryPage
from app.services import report_service
from app.services import statuses as st

router = APIRouter(tags=["history and reports"])


def completed_scan_or_error(db: Session, scan_id: int) -> Scan:
    scan = get_scan_or_404(db, scan_id)
    if scan.status != st.COMPLETED:
        raise HTTPException(status_code=409, detail="A report is only available for a completed scan.")
    return scan


def record_report(db: Session, scan: Scan, fmt: str, size: int, report: dict) -> None:
    """Stores small metadata about the generated report (not the whole report)."""
    db.add(ScanReport(scan_id=scan.id, format=fmt, content={
        "bytes": size, "risk_score": report["risk"]["score"],
        "findings": sum(report["risk"]["severity_counts"].values()),
    }))
    db.commit()


@router.get("/history", response_model=HistoryPage)
def history(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    status: Literal["completed", "failed", "active"] | None = None,
    db: Session = Depends(get_db),
):
    conditions = []
    if status == "active":
        conditions.append(Scan.status.in_(st.ACTIVE))
    elif status:
        conditions.append(Scan.status == status)
    total = db.scalar(select(func.count()).select_from(Scan).where(*conditions)) or 0
    scans = db.scalars(select(Scan).where(*conditions).order_by(Scan.id.desc()).offset(offset).limit(limit)).all()

    ids = [s.id for s in scans]
    deps, vulns, finds = {}, {}, {}
    if ids:
        deps = dict(db.execute(select(Dependency.scan_id, func.count())
                               .where(Dependency.scan_id.in_(ids)).group_by(Dependency.scan_id)).all())
        vulns = dict(db.execute(select(Dependency.scan_id, func.count()).select_from(Vulnerability)
                                .join(Dependency, Vulnerability.dependency_id == Dependency.id)
                                .where(Dependency.scan_id.in_(ids)).group_by(Dependency.scan_id)).all())
        finds = dict(db.execute(select(Finding.scan_id, func.count())
                                .where(Finding.scan_id.in_(ids)).group_by(Finding.scan_id)).all())
    items = [
        HistoryItem(
            id=s.id, repository_url=s.repository.url, owner=s.repository.owner, name=s.repository.name,
            branch=s.branch, config=s.config, status=s.status, error_message=s.error_message,
            created_at=s.created_at, completed_at=s.completed_at, dependency_count=deps.get(s.id, 0),
            vulnerability_count=vulns.get(s.id, 0), finding_count=finds.get(s.id, 0), risk_score=s.risk_score,
        )
        for s in scans
    ]
    return HistoryPage(items=items, total=total, limit=limit, offset=offset)


@router.get("/scans/{scan_id}/reports/json")
def report_json(scan_id: int, db: Session = Depends(get_db)):
    scan = completed_scan_or_error(db, scan_id)
    report = report_service.build_report(db, scan)
    body = json.dumps(report, indent=2, default=str)
    record_report(db, scan, "json", len(body), report)
    return Response(content=body, media_type="application/json",
                    headers={"Content-Disposition": f'attachment; filename="depguard-scan-{scan.id}.json"'})


@router.get("/scans/{scan_id}/reports/pdf")
def report_pdf(scan_id: int, db: Session = Depends(get_db)):
    scan = completed_scan_or_error(db, scan_id)
    report = report_service.build_report(db, scan)
    pdf = report_service.render_pdf(report)
    record_report(db, scan, "pdf", len(pdf), report)
    return Response(content=pdf, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="depguard-scan-{scan.id}.pdf"'})


@router.delete("/scans/{scan_id}", status_code=204)
def delete_scan(scan_id: int, db: Session = Depends(get_db)):
    scan = get_scan_or_404(db, scan_id)
    if scan.status in st.ACTIVE:
        raise HTTPException(status_code=409, detail="A running scan cannot be deleted.")
    db.delete(scan)
    db.commit()
    return Response(status_code=204)
