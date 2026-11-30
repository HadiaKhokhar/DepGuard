import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.database.session import get_db
from app.main import app
from app.models import Scan, ScanReport
from app.services import scan_service
from app.tests.test_security_pipeline import FakeOsv, analyze, db, make_scan, raw  # noqa: F401,F811


@pytest.fixture
def client(db):  # noqa: F811
    def override():
        yield db

    app.dependency_overrides[get_db] = override
    yield TestClient(app)
    app.dependency_overrides.clear()


def completed_scan(db, summary=None):  # noqa: F811
    scan = make_scan(db)
    vuln = raw("GHSA-1111-2222-3333", "d")
    if summary:
        vuln["summary"] = summary
    analyze(db, scan, FakeOsv({"d@1.0.0": [vuln]}))
    scan.status = "completed"
    db.commit()
    return scan


def test_json_report_contains_every_section(client, db):  # noqa: F811
    scan = completed_scan(db)
    response = client.get(f"/api/scans/{scan.id}/reports/json")
    assert response.status_code == 200
    assert "attachment" in response.headers["content-disposition"]
    report = response.json()
    for key in ("repository", "scan", "coverage", "dependency_summary", "risk", "vulnerabilities",
                "vulnerability_findings", "supply_chain_findings", "graph_summary", "remediation",
                "limitations", "disclaimer"):
        assert key in report
    assert report["repository"]["owner"] == "o"
    assert report["dependency_summary"]["total"] == 5 and report["dependency_summary"]["direct"] == 3
    assert report["graph_summary"]["nodes"] == 6
    findings = report["vulnerability_findings"]
    assert len(findings) == 1 and findings[0]["evidence"]["path"] == ["a@1.0.0", "d@1.0.0"]
    assert report["vulnerabilities"][0]["osv_id"] == "GHSA-1111-2222-3333"
    assert report["risk"]["score"] == scan.risk_score
    assert "security" in report["coverage"]
    assert report["remediation"] and report["limitations"]


def test_pdf_report_is_a_valid_pdf_and_is_recorded(client, db):  # noqa: F811
    scan = completed_scan(db)
    response = client.get(f"/api/scans/{scan.id}/reports/pdf")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF") and len(response.content) > 2000
    assert len(list(db.scalars(select(ScanReport)))) == 1


def test_pdf_survives_markup_in_advisory_text(client, db):  # noqa: F811
    scan = completed_scan(db, summary="<b>bold & <unclosed <script>alert(1)</script>")
    response = client.get(f"/api/scans/{scan.id}/reports/pdf")
    assert response.status_code == 200 and response.content.startswith(b"%PDF")


def test_report_needs_a_completed_scan(client, db):  # noqa: F811
    scan = make_scan(db)                      # status: parsing_dependencies
    assert client.get(f"/api/scans/{scan.id}/reports/json").status_code == 409
    assert client.get(f"/api/scans/{scan.id}/reports/pdf").status_code == 409
    assert client.get("/api/scans/99999/reports/json").status_code == 404


def test_history_has_counts(client, db):  # noqa: F811
    scan = completed_scan(db)
    body = client.get("/api/history").json()
    item = body["items"][0]
    assert body["total"] == 1 and item["id"] == scan.id
    assert item["dependency_count"] == 5 and item["vulnerability_count"] == 1
    assert item["finding_count"] >= 1 and item["risk_score"] == scan.risk_score
    assert client.get("/api/history?status=failed").json()["total"] == 0
    assert client.get("/api/history?status=completed").json()["total"] == 1


def test_delete_scan(client, db):  # noqa: F811
    scan = completed_scan(db)
    assert client.delete(f"/api/scans/{scan.id}").status_code == 204
    assert client.get(f"/api/scans/{scan.id}").status_code == 404
    running = make_scan(db)
    assert client.delete(f"/api/scans/{running.id}").status_code == 409


def test_interrupted_scans_are_marked_failed(db):  # noqa: F811
    stuck = make_scan(db)
    stuck.status = "checking_vulnerabilities"
    done = completed_scan(db)
    db.commit()
    assert scan_service.fail_interrupted_scans(db) == 1
    db.refresh(stuck)
    db.refresh(done)
    assert stuck.status == "failed" and "restarted" in stuck.error_message
    assert done.status == "completed"
    assert db.scalar(select(Scan.id).where(Scan.id == stuck.id)) is not None


def test_invalid_url_is_rejected_and_headers_are_set(client):
    response = client.post("/api/scans", json={"repository_url": "https://evil.com/a/b"})
    assert response.status_code == 422 and "github.com" in response.json()["detail"]
    assert client.post("/api/scans", json={}).status_code == 422
    health = client.get("/api/health")
    assert health.headers["x-content-type-options"] == "nosniff"
    assert health.headers["x-frame-options"] == "DENY"
