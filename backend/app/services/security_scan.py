"""Runs the security stages for one scan, setting the REAL status before each stage:
building_graph -> checking_vulnerabilities -> analyzing_supply_chain -> calculating_risk
"""
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.algorithms.bfs import bfs
from app.algorithms.trace import StepRecorder
from app.models import Dependency, Finding, Scan, Vulnerability
from app.services import risk_service, statuses as st
from app.services import supply_chain_service as sc
from app.services.graph_service import ROOT_ID, load_graph
from app.services.osv_service import ParsedVuln, parse_vuln, unavailable_vuln
from app.services.registry_service import RegistryError

REGISTRY_LIMITS = {"quick": 0, "full": 300, "audit": 600}
BULK_THRESHOLD = 20


def _set_extra(dep, **values) -> None:
    dep.extra = {**(dep.extra or {}), **values}     # reassign so SQLAlchemy sees the change


def _vuln_row(dep, pv: ParsedVuln) -> Vulnerability:
    return Vulnerability(
        dependency_id=dep.id, osv_id=pv.osv_id[:100], cve_id=pv.cve_id, summary=pv.summary,
        details=pv.details, severity=pv.severity, cvss_score=pv.cvss_score,
        fixed_version=pv.fixed_version, affected=pv.affected, references=pv.references,
        is_malicious=pv.is_malicious, published=pv.published, modified=pv.modified,
    )


def _vuln_candidate(dep, group: list[ParsedVuln], path) -> dict:
    pv = group[0]
    name_ver = f"{dep.name}@{dep.resolved_version}"
    base_ev = {
        "osv_id": pv.osv_id, "cve_id": pv.cve_id, "aliases": pv.aliases[:10],
        "installed_version": dep.resolved_version, "fixed_version": pv.fixed_version,
        "cvss_score": pv.cvss_score, "severity_source": pv.severity_source, "match_check": pv.match,
        "path": path, "depth": (len(path) - 1) if path else None,
        "references": [r["url"] for r in pv.references[:5]],
    }
    if len(group) > 1:
        base_ev["also_known_as"] = [g.osv_id for g in group[1:]]
    confidence = {"confirmed": "confirmed", "unverified": "high"}.get(pv.match, "medium")

    if pv.is_malicious:
        return sc.make_candidate(
            dep, "malicious_package", "malicious", "confirmed", "confirmed",
            "Known malicious package",
            f"{name_ver} is listed as malicious in the OSV/OpenSSF malicious-packages data ({pv.osv_id}). "
            + (pv.summary or ""),
            "Remove this package immediately, rotate any secrets the install environment could reach, "
            "and review the lockfile history to see how it was added.",
            fix_available=False, evidence=base_ev, dedupe=f"malicious:{pv.osv_id}",
        )

    fixed = pv.fixed_version
    if fixed:
        fix = f"Upgrade {dep.name} to {fixed} or later."
    else:
        fix = ("No fixed version is listed in the advisory. Check its references for mitigations "
               "or consider replacing the package.")
    if not dep.is_direct and path and len(path) > 1:
        fix += (f" It is pulled in through {path[0]}: upgrade that direct dependency, or force a patched "
                "version with npm overrides, pnpm overrides or yarn resolutions.")
    note = "" if pv.match != "details_unavailable" else (
        " Advisory details could not be downloaded; the version match comes from OSV and was not verified locally.")
    return sc.make_candidate(
        dep, "vulnerability", "vulnerability", "confirmed", confidence,
        pv.summary or f"Known vulnerability {pv.cve_id or pv.osv_id}",
        f"{pv.summary or 'A known vulnerability'} ({pv.cve_id or pv.osv_id}) affects {name_ver}.{note}",
        fix, fix_available=bool(fixed), evidence=base_ev,
        dedupe=f"advisory:{pv.cve_id or pv.osv_id}",
        severity=pv.severity, cvss=pv.cvss_score,
    )


def _check_vulnerabilities(db: Session, deps, osv, bfs_result, sec: dict) -> list[dict]:
    resolvable = [d for d in deps if d.resolved_version]
    sec["vulnerability_skipped_unresolved"] = len(deps) - len(resolvable)
    sec["advisory_detail_failures"] = 0
    sec["dropped_by_local_verification"] = 0
    if not resolvable:
        sec["vulnerability_check"] = "skipped"
        sec["checks_skipped"].append("vulnerabilities (no resolved versions)")
        return []

    id_lists = osv.query_batch([(d.name, d.resolved_version) for d in resolvable])
    failed = sum(1 for x in id_lists if x is None)
    sec["osv_failed_packages"] = failed
    sec["osv_paginated_results"] = getattr(osv, "paginated_results", 0)
    sec["vulnerability_check"] = "failed" if failed == len(resolvable) else "partial" if failed else "completed"
    sec["vulnerability_checked_packages"] = len(resolvable) - failed
    sec["checks_run"].append("vulnerabilities")
    sec["checks_run"].append("malicious packages")

    unique_ids = sorted({i for ids in id_lists if ids for i in ids})
    raw = osv.fetch_many(unique_ids) if unique_ids else {}

    candidates: list[dict] = []
    for dep, ids in zip(resolvable, id_lists):
        if ids is None:
            _set_extra(dep, osv="failed")
            continue
        _set_extra(dep, osv="checked")
        parsed, seen = [], set()
        for vid in ids:
            if vid in seen:
                continue
            seen.add(vid)
            detail = raw.get(vid)
            if detail is None:
                sec["advisory_detail_failures"] += 1
                parsed.append(unavailable_vuln(vid))
                continue
            pv = parse_vuln(detail, dep.name, dep.resolved_version)
            if pv.withdrawn:
                continue
            if pv.match == "not_affected":
                sec["dropped_by_local_verification"] += 1
                continue
            parsed.append(pv)
        groups: dict[str, list[ParsedVuln]] = {}
        for pv in parsed:
            db.add(_vuln_row(dep, pv))
            groups.setdefault(pv.cve_id or pv.osv_id, []).append(pv)
        path_keys = bfs_result.path_to(dep.package_key)
        path = [k for k in path_keys if k != ROOT_ID] if path_keys else None
        for group in groups.values():
            candidates.append(_vuln_candidate(dep, group, path))
    return candidates


def _supply_chain(db: Session, scan: Scan, deps, registry, config: str, sec: dict) -> list[dict]:
    out: list[dict] = []
    lockfile = bool(scan.lockfile_present)
    sec["checks_run"] += ["source", "integrity"]
    if not lockfile:
        out.append(sc.no_lockfile_candidate())

    integrity: list[dict] = []
    for dep in deps:
        out += sc.analyze_source(dep)
        if lockfile and dep.resolved_version:
            integrity += sc.analyze_integrity(dep)
    for subtype in ("integrity_missing", "integrity_weak"):
        items = [c for c in integrity if c["subtype"] == subtype]
        if len(items) > BULK_THRESHOLD:
            out.append(sc.bulk_candidate(subtype, items))
        else:
            out += items

    limit = REGISTRY_LIMITS[config]
    reg = {"limit": limit, "checked": 0, "failed": 0, "not_found": 0,
           "skipped_non_npm_source": 0, "not_attempted_over_limit": 0}
    if limit == 0:
        sec["checks_skipped"].append("outdated, deprecated, provenance, license (not part of Quick Scan)")
    else:
        eligible = []
        for dep in deps:
            if not dep.resolved_version:
                continue
            if sc.uses_standard_registry(dep):
                eligible.append(dep)
            else:
                reg["skipped_non_npm_source"] += 1
                _set_extra(dep, registry="skipped_non_npm_source", provenance="unsupported")
        eligible.sort(key=lambda d: (not d.is_direct, d.name))     # direct dependencies first
        batch = eligible[:limit]
        reg["not_attempted_over_limit"] = len(eligible) - len(batch)

        def fetch(dep):
            try:
                return registry.fetch_meta(dep.name, dep.resolved_version)
            except RegistryError:
                return None

        with ThreadPoolExecutor(max_workers=8) as pool:
            metas = list(pool.map(fetch, batch))
        for dep, meta in zip(batch, metas):
            if meta is None:
                reg["failed"] += 1
                _set_extra(dep, registry="failed")
                continue
            if not meta.found:
                reg["not_found"] += 1
                _set_extra(dep, registry="not_found")
                continue
            reg["checked"] += 1
            dep.latest_version = (meta.latest_version or "")[:100] or None
            dep.is_deprecated = meta.deprecated
            if meta.license and not dep.license:
                dep.license = meta.license[:200]
            candidates, info = sc.analyze_registry(dep, meta)
            _set_extra(dep, registry="checked", **info)
            out += candidates
        sec["checks_run"] += ["outdated", "deprecated", "provenance"]

    if config == "audit":
        for dep in deps:
            out += sc.analyze_license(dep, (dep.extra or {}).get("registry") == "checked")
        sec["checks_run"].append("license")
    elif limit:
        sec["checks_skipped"].append("license review (Dependency Audit only)")
    sec["registry"] = reg
    return out


def _score_and_save(db: Session, scan: Scan, candidates: list[dict], sec: dict) -> None:
    rows = []
    for c in candidates:
        score, severity, breakdown = risk_service.score_candidate(c)
        c["evidence"]["score_breakdown"] = breakdown
        dep = c["dep"]
        rows.append(Finding(
            scan_id=scan.id, dependency_id=dep.id if dep is not None else None,
            category=c["category"], severity=severity, risk_score=score,
            confidence=c["confidence"], is_confirmed=c["is_confirmed"], evidence=c["evidence"],
            explanation=c["explanation"], remediation=c["remediation"], fix_available=c["fix_available"],
        ))
    db.add_all(rows)
    scan.risk_score = risk_service.compute_overall(rows)
    sec["risk"] = {
        "formula": risk_service.RISK_FORMULA,
        "finding_count": len(rows),
        "limitations": "Application-defined assessment, not a guarantee of security. "
                       "Absence of findings is not proof a package is safe.",
    }
    scan.coverage = {**(scan.coverage or {}), "security": sec}
    db.commit()


def run_security_analysis(db: Session, scan: Scan, set_status, osv, registry) -> None:
    config = scan.config if scan.config in REGISTRY_LIMITS else "quick"
    sec: dict = {"config": config, "checks_run": [], "checks_skipped": []}

    set_status(st.BUILDING_GRAPH)
    deps = list(db.scalars(select(Dependency).where(Dependency.scan_id == scan.id).order_by(Dependency.id)))
    sg = load_graph(db, scan.id)
    bfs_result = bfs(sg.graph, ROOT_ID, StepRecorder(0))
    sec["graph"] = {"nodes": sg.graph.node_count, "edges": sg.graph.edge_count,
                    "reachable_from_root": bfs_result.visited_count}

    set_status(st.CHECKING_VULNERABILITIES)
    candidates = _check_vulnerabilities(db, deps, osv, bfs_result, sec)

    set_status(st.ANALYZING)
    candidates += _supply_chain(db, scan, deps, registry, config, sec)

    set_status(st.CALCULATING_RISK)
    _score_and_save(db, scan, candidates, sec)
