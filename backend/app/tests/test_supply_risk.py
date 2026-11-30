from types import SimpleNamespace

from app.services import risk_service as rs
from app.services import supply_chain_service as sc
from app.services.registry_service import RegistryMeta


def dep(name="a", version="1.0.0", **kw):
    base = dict(name=name, resolved_version=version, package_key=f"{name}@{version}", source=None,
                integrity=None, license=None, is_direct=True, scope="production")
    base.update(kw)
    return SimpleNamespace(**base)


def subtypes(cands):
    return [c["subtype"] for c in cands]


def finding(severity, score, category="vulnerability", key=None, subtype="vulnerability"):
    return SimpleNamespace(severity=severity, risk_score=score, category=category,
                           evidence={"dedupe_key": key or f"k{score}{severity}", "subtype": subtype})


# ---------------------------------------------------------------- source / integrity
def test_source_checks():
    assert sc.analyze_source(dep()) == []
    assert sc.analyze_source(dep(source="https://registry.npmjs.org/a/-/a-1.0.0.tgz")) == []
    assert sc.analyze_source(dep(source="https://registry.yarnpkg.com/a/-/a-1.0.0.tgz#abc")) == []
    assert subtypes(sc.analyze_source(dep(source="http://registry.npmjs.org/a.tgz"))) == ["source_insecure"]
    assert subtypes(sc.analyze_source(dep(source="https://evil.example/a.tgz"))) == ["source_nonstandard"]
    assert subtypes(sc.analyze_source(dep(source="git+ssh://git@github.com/x/y.git"))) == ["source_nonstandard"]
    assert sc.uses_standard_registry(dep()) and not sc.uses_standard_registry(dep(source="https://evil.example/a"))


def test_integrity_checks():
    assert subtypes(sc.analyze_integrity(dep())) == ["integrity_missing"]
    assert subtypes(sc.analyze_integrity(dep(integrity="sha1-abc"))) == ["integrity_weak"]
    assert subtypes(sc.analyze_integrity(dep(integrity="md5-abc"))) == ["integrity_weak"]
    assert sc.analyze_integrity(dep(integrity="sha512-abc")) == []
    assert sc.analyze_integrity(dep(integrity="yarn-berry:abc")) == []
    assert sc.analyze_integrity(dep())[0]["evidence"]["evidence_type"] == "missing_evidence"


def test_bulk_candidate_collapses_many():
    items = [sc.analyze_integrity(dep(name=f"p{i}"))[0] for i in range(30)]
    bulk = sc.bulk_candidate("integrity_missing", items)
    assert bulk["dep"] is None and bulk["evidence"]["count"] == 30 and "30 packages" in bulk["evidence"]["title"]


# ---------------------------------------------------------------- registry
def meta(**kw):
    base = dict(found=True, version_found=True, latest_version="1.0.0")
    base.update(kw)
    return RegistryMeta(**base)


def test_deprecated_and_outdated():
    cands, info = sc.analyze_registry(dep(), meta(deprecated=True, deprecated_message="use b", latest_version="3.0.0"))
    assert {"deprecated", "outdated_major", "provenance_missing"} <= set(subtypes(cands))
    assert info["provenance"] == "missing"
    minor, _ = sc.analyze_registry(dep(), meta(latest_version="1.2.0", has_attestation=True))
    assert subtypes(minor) == ["outdated"]


def test_transitive_gets_no_outdated_or_provenance_findings():
    cands, _ = sc.analyze_registry(dep(is_direct=False), meta(latest_version="9.0.0"))
    assert cands == []


def test_up_to_date_with_attestation_is_clean_and_unverified():
    cands, info = sc.analyze_registry(dep(), meta(has_attestation=True))
    assert cands == [] and info["provenance"] == "unverified"


def test_integrity_mismatch_only_when_both_sha512_and_different():
    d = dep(integrity="sha512-AAA")
    assert "integrity_mismatch" in subtypes(sc.analyze_registry(d, meta(integrity="sha512-BBB", has_attestation=True))[0])
    assert sc.analyze_registry(d, meta(integrity="sha512-AAA", has_attestation=True))[0] == []
    assert sc.analyze_registry(dep(integrity="sha1-x"), meta(integrity="sha512-BBB", has_attestation=True))[0] == []


# ---------------------------------------------------------------- license
def test_license_rules():
    assert sc.analyze_license(dep(license="MIT"), True) == []
    assert sc.analyze_license(dep(license=None), False) == []             # no evidence either way
    assert subtypes(sc.analyze_license(dep(license=None), True)) == ["license_missing"]
    assert subtypes(sc.analyze_license(dep(license="UNLICENSED"), False)) == ["license_missing"]
    assert subtypes(sc.analyze_license(dep(license="GPL-3.0-only"), True)) == ["license_copyleft"]
    assert subtypes(sc.analyze_license(dep(license="AGPL-3.0"), True)) == ["license_copyleft"]
    assert sc.analyze_license(dep(license="(MIT OR GPL-3.0)"), True) == []   # permissive choice exists
    assert sc.analyze_license(dep(license="LGPL-3.0"), True) == []


# ---------------------------------------------------------------- scoring
def vuln_candidate(d, **kw):
    base = dict(dep=d, category="vulnerability", subtype="vulnerability", severity="high", cvss=None,
                fix_available=True)
    base.update(kw)
    return base


def test_vulnerability_scoring():
    assert rs.score_candidate(vuln_candidate(dep(is_direct=False)))[:2] == (70.0, "high")
    assert rs.score_candidate(vuln_candidate(dep(is_direct=True)))[0] == 75.0
    assert rs.score_candidate(vuln_candidate(dep(is_direct=False), fix_available=False))[0] == 75.0
    assert rs.score_candidate(vuln_candidate(dep(is_direct=False), cvss=9.8, severity="critical"))[0] == 98.0
    score, severity, bd = rs.score_candidate(vuln_candidate(dep(is_direct=False, scope="development")))
    assert score == 52.5 and severity == "high" and bd["development_factor"] == 0.75


def test_unrated_advisory_is_assumed_medium_and_recorded():
    score, severity, bd = rs.score_candidate(vuln_candidate(dep(is_direct=False), severity="unknown"))
    assert severity == "medium" and score == 45.0 and "assumption" in bd


def test_malicious_and_heuristic_scoring():
    cand = {"dep": dep(), "category": "malicious_package", "subtype": "malicious"}
    assert rs.score_candidate(cand)[:2] == (100.0, "critical")
    score, severity, _ = rs.score_candidate({"dep": dep(is_direct=False), "category": "deprecated", "subtype": "deprecated"})
    assert (score, severity) == (25.0, "low")
    assert rs.score_candidate({"dep": dep(), "category": "integrity", "subtype": "integrity_mismatch"})[1] == "high"


# ---------------------------------------------------------------- overall + heap
def test_overall_score_rules():
    assert rs.compute_overall([]) == 0.0
    assert rs.compute_overall([finding("high", 70)]) == 70.0
    assert rs.compute_overall([finding("high", 70, key="same"), finding("high", 70, key="same")]) == 70.0
    assert rs.compute_overall([finding("high", 70, key="a"), finding("high", 70, key="b")]) == 91.0
    assert rs.compute_overall([finding("critical", 100, "malicious_package", subtype="malicious")]) == 100.0


def test_heuristic_findings_barely_move_the_score():
    noise = [finding("low", 8, "outdated", key=f"o{i}", subtype="outdated") for i in range(40)]
    assert rs.compute_overall(noise) < 30          # 25 findings x weight 0.15 x score 8 = 26.1
    assert rs.compute_overall(noise + [finding("high", 70)]) > 70


def test_prioritize_uses_severity_then_risk():
    items = [finding("low", 30, key="1"), finding("critical", 90, key="2"),
             finding("high", 80, key="3"), finding("critical", 95, key="4"), finding("high", 60, key="5")]
    ordered = rs.prioritize(items)
    assert [(f.severity, f.risk_score) for f in ordered] == [
        ("critical", 95), ("critical", 90), ("high", 80), ("high", 60), ("low", 30)]


def test_risk_label():
    assert rs.risk_label(None) is None and rs.risk_label(10) == "Low" and rs.risk_label(100) == "Critical"
