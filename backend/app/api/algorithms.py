"""Graph and algorithm endpoints. Every response is computed from the stored scan."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.scans import get_scan_or_404
from app.database.session import get_db
from app.models import Dependency, Finding
from app.services import graph_service, lab_service

router = APIRouter(tags=["graph and algorithms"])


def graph_for(db: Session, scan_id: int) -> graph_service.ScanGraph:
    scan = get_scan_or_404(db, scan_id)
    if scan.status != "completed":
        raise HTTPException(status_code=409, detail="The scan has not completed yet.")
    return graph_service.load_graph(db, scan_id)


@router.get("/scans/{scan_id}/graph")
def get_graph(scan_id: int, max_nodes: int = Query(1500, ge=10, le=5000), db: Session = Depends(get_db)):
    payload = graph_service.graph_payload(graph_for(db, scan_id), max_nodes)
    flagged = set(db.scalars(
        select(Finding.dependency_id).where(
            Finding.scan_id == scan_id,
            Finding.category.in_(("vulnerability", "malicious_package")),
            Finding.dependency_id.is_not(None),
        )
    ))
    for node in payload["nodes"]:
        node["vulnerable"] = node["db_id"] in flagged
    payload["stats"]["vulnerable_nodes"] = len(flagged)
    return payload

@router.get("/scans/{scan_id}/algorithms/bfs")
def run_bfs(scan_id: int, target: str | None = Query(None, max_length=300), db: Session = Depends(get_db)):
    sg = graph_for(db, scan_id)
    try:
        return graph_service.bfs_report(sg, target)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/scans/{scan_id}/algorithms/dfs")
def run_dfs(scan_id: int, db: Session = Depends(get_db)):
    return graph_service.dfs_report(graph_for(db, scan_id))


@router.get("/scans/{scan_id}/algorithms/topological-sort")
def run_topological_sort(scan_id: int, db: Session = Depends(get_db)):
    return graph_service.topo_report(graph_for(db, scan_id))


@router.get("/scans/{scan_id}/algorithms/priority-queue")
def run_priority_queue(scan_id: int, count: int = Query(10, ge=2, le=30), db: Session = Depends(get_db)):
    return lab_service.heap_lab(graph_for(db, scan_id), count)


@router.get("/scans/{scan_id}/algorithms/merge-sort")
def run_merge_sort(
    scan_id: int, count: int = Query(8, ge=2, le=16), reverse: bool = False, db: Session = Depends(get_db),
):
    return lab_service.merge_sort_lab(graph_for(db, scan_id), count, reverse)


@router.get("/scans/{scan_id}/algorithms/binary-search")
def run_binary_search(
    scan_id: int, target: str | None = Query(None, max_length=300), db: Session = Depends(get_db),
):
    return lab_service.binary_search_lab(graph_for(db, scan_id), target)


@router.get("/scans/{scan_id}/dependencies/{package_id}/paths")
def get_paths(scan_id: int, package_id: int, db: Session = Depends(get_db)):
    sg = graph_for(db, scan_id)
    dep = db.get(Dependency, package_id)
    if dep is None or dep.scan_id != scan_id:
        raise HTTPException(status_code=404, detail="Dependency not found.")
    return graph_service.package_paths(sg, dep.package_key)
