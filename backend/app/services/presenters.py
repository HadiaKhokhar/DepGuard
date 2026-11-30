"""Turns database rows into API schemas."""
from app.schemas.security import FindingOut, VulnOut


def finding_out(f, dep) -> FindingOut:
    ev = f.evidence or {}
    return FindingOut(
        id=f.id, dependency_id=f.dependency_id,
        package=dep.name if dep else None, version=dep.resolved_version if dep else None,
        is_direct=dep.is_direct if dep else None, scope=dep.scope if dep else None,
        category=f.category, subtype=ev.get("subtype"), severity=f.severity, risk_score=f.risk_score,
        confidence=f.confidence, is_confirmed=f.is_confirmed, evidence_type=ev.get("evidence_type"),
        title=ev.get("title"), explanation=f.explanation, remediation=f.remediation,
        fix_available=f.fix_available, evidence=ev,
    )


def vuln_out(v, dep) -> VulnOut:
    return VulnOut(
        id=v.id, dependency_id=v.dependency_id, package=dep.name, version=dep.resolved_version,
        is_direct=dep.is_direct, scope=dep.scope, osv_id=v.osv_id, cve_id=v.cve_id,
        summary=v.summary, severity=v.severity, cvss_score=v.cvss_score,
        fixed_version=v.fixed_version, references=v.references, is_malicious=v.is_malicious,
        published=v.published, modified=v.modified,
    )
