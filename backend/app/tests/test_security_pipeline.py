from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.database.session import Base
from app.models import Dependency, Finding, Repository, Scan, Vulnerability
from app.services import scan_service
from app.services.dependency_service import extract_dependencies
from app.services.registry_service import RegistryMeta
from app.services.security_scan import run_security_analysis
from app.tests.test_parsers import NPM_V3, PKG


@pytest.fixture
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as session:
        yield session


def make_scan(db, config="quick", files=None):
    files = files or {"package.json": PKG, "package-lock.json": NPM_V3}
    result = extract_dependencies(files)
    repo = db.scalar(select(Repository).where(Repository.owner == "o", Repository.name == "r"))
    if repo is None:
        repo = Repository(owner="o", name="r", url="https://github.com/o/r")
        db.add(repo)
        db.flush()
    scan = Scan(repository_id=repo.id, branch="main", config=config, status="parsing_dependencies")
    db.add(scan)
    db.flush()
    scan_service._save(db, scan, SimpleNamespace(root_files=list(files), unsupported=[]), result)
    db.commit()
    return scan


def raw(vuln_id, name, fixed="1.0.5", aliases=(), severity="HIGH"):
    return {
        "id": vuln_id, "aliases": list(aliases), "summary": f"Problem in {name}",
        "database_specific": {"severity": severity},
        "affected": [{"package": {"ecosystem": "npm", "name": name},
                      "ranges": [{"type": "SEMVER", "events": [{"introduced": "0"}, {"fixed": fixed}]}]}],
    }


class FakeOsv:
    paginated_results = 0

    def __init__(self, vulns=None, fail=False):
        self.vulns, self.fail, self.queries = vulns or {}, fail, 0

    def query_batch(self, packages):
        self.queries += 1
        if self.fail:
            return [None] * len(packages)
        return [[v["id"] for v in self.vulns.get(f"{n}@{ver}", [])] for n, ver in packages]

    def fetch_many(self, ids):
        table = {v["id"]: v for vs in self.vulns.values() for v in vs}
        return {i: table.get(i) for i in ids}


class FakeRegistry:
    def __init__(self, metas=None):
        self.metas, self.calls = metas or {}, []

    def fetch_meta(self, name, version):
        self.calls.append((name, version))
        return self.metas.get(f"{name}@{version}", RegistryMeta(found=True, version_found=True, latest_version=version))


def analyze(db, scan, osv, registry=None):
    statuses = []

    def set_status(status):
        scan.status = status
        statuses.append(status)
        db.commit()

    reg = registry or FakeRegistry()
    run_security_analysis(db, scan, set_status, osv, reg)
    return statuses, reg


def findings(db, scan):
    return list(db.scalars(select(Finding).where(Finding.scan_id == scan.id)))


def test_vulnerability_is_found_with_real_path_and_fix(db):
    scan = make_scan(db)
    statuses, reg = analyze(db, scan, FakeOsv({"d@1.0.0": [raw("GHSA-1111-2222-3333", "d")]}))

    assert statuses == ["building_graph", "checking_vulnerabilities", "analyzing_supply_chain", "calculating_risk"]
    assert reg.calls == []                                   # Quick Scan makes no registry calls
    assert db.scalar(select(Vulnerability.id)) is not None
    vuln = next(f for f in findings(db, scan) if f.category == "vulnerability")
    assert vuln.severity == "high" and vuln.fix_available is True and vuln.confidence == "confirmed"
    assert vuln.evidence["path"] == ["a@1.0.0", "d@1.0.0"] and vuln.evidence["fixed_version"] == "1.0.5"
    assert scan.risk_score >= 70
    assert scan.coverage["security"]["vulnerability_check"] == "completed"
    d1 = db.scalar(select(Dependency).where(Dependency.package_key == "d@1.0.0"))
    assert d1.extra["osv"] == "checked"


def test_not_affected_version_is_dropped_not_reported(db):
    scan = make_scan(db)
    analyze(db, scan, FakeOsv({"d@1.0.0": [raw("GHSA-1111-2222-3333", "d", fixed="0.5.0")]}))
    assert [f for f in findings(db, scan) if f.category == "vulnerability"] == []
    assert scan.coverage["security"]["dropped_by_local_verification"] == 1


def test_confirmed_malicious_package_scores_100(db):
    scan = make_scan(db)
    mal = {"id": "MAL-2024-1", "summary": "Malicious code in a",
           "affected": [{"package": {"ecosystem": "npm", "name": "a"}, "versions": ["1.0.0"]}]}
    analyze(db, scan, FakeOsv({"a@1.0.0": [mal]}))
    f = next(x for x in findings(db, scan) if x.category == "malicious_package")
    assert f.severity == "critical" and f.risk_score == 100.0 and f.is_confirmed
    assert scan.risk_score == 100.0


def test_aliases_are_one_finding_but_both_advisories_are_stored(db):
    scan = make_scan(db)
    one = raw("GHSA-1111-2222-3333", "d", aliases=["CVE-2024-1"])
    two = raw("OSV-2024-9", "d", aliases=["CVE-2024-1"])
    analyze(db, scan, FakeOsv({"d@1.0.0": [one, two]}))
    vulns = [f for f in findings(db, scan) if f.category == "vulnerability"]
    assert len(vulns) == 1 and vulns[0].evidence["also_known_as"] == ["OSV-2024-9"]
    assert len(list(db.scalars(select(Vulnerability)))) == 2


def test_osv_failure_is_reported_not_treated_as_safe(db):
    scan = make_scan(db)
    analyze(db, scan, FakeOsv(fail=True))
    assert scan.coverage["security"]["vulnerability_check"] == "failed"
    assert list(db.scalars(select(Vulnerability))) == []
    assert all(d.extra["osv"] == "failed" for d in db.scalars(select(Dependency)))
    assert scan.risk_score is not None


def test_no_lockfile_skips_vulnerability_matching_and_says_so(db):
    scan = make_scan(db, files={"package.json": PKG})
    osv = FakeOsv()
    analyze(db, scan, osv)
    assert osv.queries == 0 and scan.coverage["security"]["vulnerability_check"] == "skipped"
    assert any((f.evidence or {}).get("subtype") == "no_lockfile" for f in findings(db, scan))


def test_missing_integrity_findings_are_marked_as_missing_evidence(db):
    scan = make_scan(db)
    analyze(db, scan, FakeOsv())
    missing = [f for f in findings(db, scan) if (f.evidence or {}).get("subtype") == "integrity_missing"]
    assert missing and all(f.evidence["evidence_type"] == "missing_evidence" and not f.is_confirmed for f in missing)


def test_full_scan_adds_registry_findings(db):
    scan = make_scan(db, config="full")
    metas = {
        "b@2.0.0": RegistryMeta(found=True, version_found=True, latest_version="2.0.0",
                                deprecated=True, deprecated_message="use c"),
        "c@3.0.0": RegistryMeta(found=True, version_found=True, latest_version="4.0.0", has_attestation=True),
    }
    _, reg = analyze(db, scan, FakeOsv(), FakeRegistry(metas))
    categories = {f.category for f in findings(db, scan)}
    assert {"deprecated", "outdated", "provenance"} <= categories
    # a@1.0.0 resolves from https://r/a.tgz (not the public registry), so it is skipped, not queried.
    assert len(reg.calls) == 4 and ("a", "1.0.0") not in reg.calls
    registry = scan.coverage["security"]["registry"]
    assert registry["checked"] == 4 and registry["skipped_non_npm_source"] == 1
    a = db.scalar(select(Dependency).where(Dependency.package_key == "a@1.0.0"))
    assert a.extra["provenance"] == "unsupported"
    c = db.scalar(select(Dependency).where(Dependency.package_key == "c@3.0.0"))
    assert c.latest_version == "4.0.0" and c.extra["provenance"] == "unverified"
    b = db.scalar(select(Dependency).where(Dependency.package_key == "b@2.0.0"))
    assert b.is_deprecated is True


def test_registry_failure_is_counted_per_package(db):
    scan = make_scan(db, config="full")

    class Failing(FakeRegistry):
        def fetch_meta(self, name, version):
            from app.services.registry_service import RegistryError
            raise RegistryError("down")

    analyze(db, scan, FakeOsv(), Failing())
    registry = scan.coverage["security"]["registry"]
    assert registry["failed"] == 4 and registry["checked"] == 0
def test_audit_scan_reports_license_issues(db):
    scan = make_scan(db, config="audit")
    metas = {"d@1.0.0": RegistryMeta(found=True, version_found=True, latest_version="1.0.0", license="GPL-3.0-only")}
    analyze(db, scan, FakeOsv(), FakeRegistry(metas))
    assert any((f.evidence or {}).get("subtype") == "license_copyleft" for f in findings(db, scan))
    assert "license" in scan.coverage["security"]["checks_run"]
