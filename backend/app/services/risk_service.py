"""Risk assessment: documented, reproducible scoring.

PER-FINDING SCORE (0-100)
  vulnerability : base = CVSS v3 score * 10 when known, else by severity
                  (critical 90, high 70, medium 45, low 20). An advisory with no rating
                  is assumed MEDIUM and the assumption is recorded in the breakdown.
  malicious     : always 100 (confirmed OpenSSF/OSV MAL- record).
  other         : fixed base per subtype (SUBTYPE_BASE).
  adjustments   : +5 direct dependency (vulnerabilities), +5 no fix available
                  (vulnerabilities), x0.75 for development-scope packages.
  severity      : vulnerabilities keep the ADVISORY's severity. Others: >=70 high,
                  >=40 medium, else low (heuristics are never labelled critical).

OVERALL SCORE
  1. Keep the highest-scoring finding for each dedupe_key (identical advisories count once).
  2. Merge-sort descending and keep the top 25.
  3. overall = 100 * (1 - PRODUCT(1 - weight_i * score_i / 100))
     weight 1.0 vulnerability/malicious, 0.8 integrity mismatch, 0.15 everything else.
  Reproducible from the stored findings (risk_score, category, evidence.dedupe_key).
  It is an application-defined assessment, NOT a guarantee of security.
"""
from app.algorithms.merge_sort import merge_sort
from app.algorithms.priority_queue import MinHeap, finding_priority

SEVERITY_BASE = {"critical": 90, "high": 70, "medium": 45, "low": 20}
SUBTYPE_BASE = {
    "integrity_mismatch": 70, "source_insecure": 45, "source_nonstandard": 30, "no_lockfile": 30,
    "deprecated": 25, "integrity_missing": 25, "outdated_major": 15, "integrity_weak": 15,
    "license_copyleft": 15, "license_missing": 10, "outdated": 8, "provenance_missing": 4,
}
TOP_N = 25
RISK_FORMULA = (
    "overall = 100 * (1 - product(1 - w*s/100)) over the top 25 unique findings; "
    "w = 1.0 vulnerability/malicious, 0.8 integrity mismatch, 0.15 other."
)


def severity_from_score(score: float) -> str:
    return "high" if score >= 70 else "medium" if score >= 40 else "low"


def score_candidate(c: dict) -> tuple[float, str, dict]:
    """Returns (score, severity, breakdown) for a candidate finding."""
    dep = c["dep"]
    if c["subtype"] == "malicious":
        return 100.0, "critical", {"base": 100, "rule": "confirmed malicious-package record"}

    severity = None
    breakdown: dict = {}
    if c["category"] == "vulnerability":
        severity = c.get("severity") or "unknown"
        if severity not in SEVERITY_BASE:
            severity = "medium"
            breakdown["assumption"] = "advisory has no severity rating; medium assumed"
        cvss = c.get("cvss")
        base = float(cvss) * 10 if cvss else float(SEVERITY_BASE[severity])
    else:
        base = float(SUBTYPE_BASE.get(c["subtype"], 10))
    breakdown["base"] = round(base, 1)

    score = base
    if dep is not None:
        if c["category"] == "vulnerability":
            if dep.is_direct:
                score += 5
                breakdown["direct_bonus"] = 5
            if not c.get("fix_available"):
                score += 5
                breakdown["no_fix_bonus"] = 5
        if dep.scope == "development":
            score *= 0.75
            breakdown["development_factor"] = 0.75
    score = round(max(0.0, min(100.0, score)), 1)
    return score, severity or severity_from_score(score), breakdown


def finding_weight(f) -> float:
    if f.category in ("vulnerability", "malicious_package"):
        return 1.0
    if (f.evidence or {}).get("subtype") == "integrity_mismatch":
        return 0.8
    return 0.15


def compute_overall(findings) -> float:
    """Overall 0-100 score from stored findings (see module docstring)."""
    best: dict = {}
    for f in findings:
        key = (f.evidence or {}).get("dedupe_key") or id(f)
        if key not in best or f.risk_score > best[key].risk_score:
            best[key] = f
    ranked = merge_sort(list(best.values()), key=lambda f: f.risk_score, reverse=True)[:TOP_N]
    keep = 1.0
    for f in ranked:
        keep *= 1 - finding_weight(f) * f.risk_score / 100
    return round(100 * (1 - keep), 1)


def prioritize(findings) -> list:
    """Most urgent first, using the hand-written binary min-heap."""
    heap = MinHeap()
    for f in findings:
        heap.push(finding_priority(f.severity, f.risk_score), f)
    ordered = []
    while not heap.is_empty():
        ordered.append(heap.pop()[1])
    return ordered


def risk_label(score) -> str | None:
    if score is None:
        return None
    return "Low" if score < 25 else "Moderate" if score < 50 else "High" if score < 75 else "Critical"
