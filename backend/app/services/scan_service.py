"""Creates scans and runs them in the background.

Statuses are REAL stages (see statuses.py), set just before each stage runs.
"""
import logging
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.url_validation import RepoRef
from app.database.session import SessionLocal
from app.models import Dependency, DependencyEdge, Repository, Scan
from app.scanner.models import ExtractionError, ExtractionResult, normalize_name
from app.services import statuses as st
from app.services.dependency_service import extract_dependencies
from app.services.github_service import GitHubClient, GitHubError, RepositorySnapshot
from app.services.osv_service import OsvClient
from app.services.registry_service import NpmRegistryClient
from app.services.security_scan import run_security_analysis

logger = logging.getLogger("depguard.scan")

MAX_ACTIVE_SCANS = 5


def count_active_scans(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(Scan).where(Scan.status.in_(st.ACTIVE))) or 0


def create_scan(db: Session, ref: RepoRef, config: str) -> Scan:
    repo = db.scalar(
        select(Repository).where(
            func.lower(Repository.owner) == ref.owner.lower(),
            func.lower(Repository.name) == ref.name.lower(),
        )
    )
    if repo is None:
        repo = Repository(owner=ref.owner, name=ref.name, url=ref.url)
        db.add(repo)
        db.flush()
    scan = Scan(repository_id=repo.id, branch="", config=config, status=st.PENDING)
    db.add(scan)
    db.commit()
    db.refresh(scan)
    return scan


def _set_status(db: Session, scan: Scan, status: str) -> None:
    scan.status = status
    db.commit()


def _fail(db: Session, scan_id: int, message: str) -> None:
    db.rollback()
    scan = db.get(Scan, scan_id)
    if scan is not None:
        scan.status = st.FAILED
        scan.error_message = message
        scan.completed_at = datetime.now(timezone.utc)
        db.commit()


def _cut(value: str | None, limit: int) -> str | None:
    return value[:limit] if value else value


def _save(db: Session, scan: Scan, snapshot: RepositorySnapshot, result: ExtractionResult) -> None:
    rows: dict[str, Dependency] = {}
    for key, rec in result.packages.items():
        rows[key] = Dependency(
            scan_id=scan.id,
            package_key=_cut(key, 300),
            name=_cut(rec.name, 214),
            normalized_name=_cut(normalize_name(rec.name), 214),
            ecosystem="npm",
            requested_version=_cut(rec.requested_version, 200),
            resolved_version=_cut(rec.version, 100),
            is_direct=rec.is_direct,
            scope=rec.scope,
            source=_cut(rec.source, 500),
            integrity=_cut(rec.integrity, 300),
            license=_cut(rec.license, 200),
        )
    db.add_all(rows.values())
    db.flush()  # assigns database ids so edges can reference them

    db.add_all(
        DependencyEdge(
            scan_id=scan.id,
            parent_id=rows[parent].id if parent is not None else None,
            child_id=rows[child].id,
            requested_range=_cut(requested, 200),
        )
        for (parent, child), requested in result.edges.items()
    )

    scan.ecosystem = "npm"
    scan.lockfile_present = result.lockfile is not None
    scan.coverage = {
        "files_found": snapshot.root_files,
        "files_used": ["package.json"] + ([result.lockfile] if result.lockfile else []),
        "lockfile": result.lockfile,
        "resolved_versions": result.resolved_versions,
        "unsupported_files": snapshot.unsupported,
        "warnings": result.warnings,
        "limitations": ["Only manifests at the repository root are analyzed."],
    }


def run_scan(scan_id: int, requested_branch: str | None) -> None:
    """Runs in a background thread with its own database session."""
    db = SessionLocal()
    try:
        scan = db.get(Scan, scan_id)
        if scan is None:
            return
        repo = scan.repository

        _set_status(db, scan, st.RETRIEVING)
        settings = get_settings()
        client = GitHubClient(token=settings.github_token or None)
        try:
            snapshot = client.fetch_snapshot(RepoRef(repo.owner, repo.name), requested_branch)
        finally:
            client.close()
        scan.branch = snapshot.branch
        repo.default_branch = snapshot.info.default_branch

        if "package.json" not in snapshot.files and snapshot.unsupported:
            found = ", ".join(f"{u['file']} ({u['ecosystem']})" for u in snapshot.unsupported)
            raise ExtractionError(
                f"Unsupported ecosystem. DepGuard currently supports npm projects only. Found: {found}."
            )

        _set_status(db, scan, st.PARSING)
        result = extract_dependencies(snapshot.files)
        _save(db, scan, snapshot, result)
        db.commit()

        osv, registry = OsvClient(), NpmRegistryClient()
        try:
            run_security_analysis(db, scan, lambda s: _set_status(db, scan, s), osv, registry)
        finally:
            osv.close()
            registry.close()

        scan.status = st.COMPLETED
        scan.completed_at = datetime.now(timezone.utc)
        db.commit()
    except (GitHubError, ExtractionError) as exc:
        _fail(db, scan_id, str(exc))
    except Exception:  # never leak internals to the user
        logger.exception("Scan %s crashed", scan_id)
        _fail(db, scan_id, "An unexpected internal error occurred while scanning.")
    finally:
        db.close()


def fail_interrupted_scans(db: Session) -> int:
    """Marks scans left in an active stage as failed.

    Background tasks die when the server stops, so after a restart no scan that
    is still 'active' can really be running. Assumes one server process.
    """
    scans = db.scalars(select(Scan).where(Scan.status.in_(st.ACTIVE))).all()
    for scan in scans:
        scan.status = st.FAILED
        scan.error_message = "The scan was interrupted because the server restarted. Start a new scan."
        scan.completed_at = datetime.now(timezone.utc)
    db.commit()
    return len(scans)
