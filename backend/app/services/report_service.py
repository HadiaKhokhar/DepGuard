"""Builds the JSON report and the PDF report from STORED scan results only.

Nothing here calls OSV, npm or GitHub: a report is a snapshot of what the scan
recorded, including its evidence, confidence, coverage and limitations.
The PDF is strictly black, white and gray. Every dynamic string is XML-escaped
before ReportLab parses it, so package names or advisory text cannot inject markup.
"""
from __future__ import annotations

import io
from datetime import datetime, timezone
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.algorithms.bfs import bfs
from app.algorithms.dfs import detect_cycles
from app.algorithms.merge_sort import merge_sort
from app.algorithms.priority_queue import SEVERITY_RANK
from app.algorithms.trace import StepRecorder
from app.models import Dependency, Finding, Scan, Vulnerability
from app.services import risk_service
from app.services.graph_service import ROOT_ID, load_graph
from app.services.presenters import finding_out, vuln_out

REPORT_VERSION = "1.0"
SEVERITIES = ["critical", "high", "medium", "low"]
MAX_PDF_ROWS = 150
DISCLAIMER = (
    "DepGuard reports known advisories and supply-chain indicators found in the scanned files. "
    "It does not detect every attack and cannot guarantee that a project is secure. "
    "Heuristic findings and missing evidence are warning signs, not confirmed attacks."
)
LIMITATIONS = [
    "Only manifests at the repository root are analyzed; monorepo workspaces are not expanded.",
    "Vulnerability matching depends on OSV.dev data and on exact versions from a lockfile.",
    "'No known advisories' means no record exists for that exact version, not that it is safe.",
    "Provenance attestations are reported as present or absent; they are not cryptographically verified.",
    "Compatibility of newer versions with your code was not checked.",
    "The risk score is an application-defined assessment, not a guarantee of security.",
]


def _remediation(findings: list[dict], limit: int = 15) -> list[dict]:
    """First `limit` distinct actions, in priority order (findings arrive heap-ordered)."""
    seen, out = set(), []
    for f in findings:
        key = (f["package"], f["remediation"])
        if key in seen:
            continue
        seen.add(key)
        out.append({"package": f["package"], "severity": f["severity"], "category": f["category"],
                    "action": f["remediation"], "fix_available": f["fix_available"]})
        if len(out) >= limit:
            break
    return out


def build_report(db: Session, scan: Scan) -> dict:
    repo = scan.repository
    deps = list(db.scalars(select(Dependency).where(Dependency.scan_id == scan.id).order_by(Dependency.id)))
    rows = db.execute(
        select(Finding, Dependency).outerjoin(Dependency, Finding.dependency_id == Dependency.id)
        .where(Finding.scan_id == scan.id)
    ).all()
    dep_of = {f.id: d for f, d in rows}
    ordered = risk_service.prioritize([f for f, _ in rows])          # custom heap
    findings = [finding_out(f, dep_of[f.id]).model_dump(mode="json") for f in ordered]

    vuln_rows = db.execute(
        select(Vulnerability, Dependency).join(Dependency, Vulnerability.dependency_id == Dependency.id)
        .where(Dependency.scan_id == scan.id)
    ).all()
    vuln_rows = merge_sort(                                            # custom merge sort
        vuln_rows, key=lambda r: (SEVERITY_RANK.get(r[0].severity, 4), -(r[0].cvss_score or 0.0), r[0].osv_id))
    vulnerabilities = [vuln_out(v, d).model_dump(mode="json") for v, d in vuln_rows]

    sg = load_graph(db, scan.id)
    reach = bfs(sg.graph, ROOT_ID, StepRecorder(0))
    cycles = detect_cycles(sg.graph, max_cycles=5)
    graph = {**sg.graph.stats(), "reachable_from_root": reach.visited_count,
             "max_depth": max(reach.distance.values(), default=0),
             "has_cycle": bool(cycles), "cycle_examples": cycles[:3]}

    direct = sum(1 for d in deps if d.is_direct)
    production = sum(1 for d in deps if d.scope == "production")
    coverage = scan.coverage or {}
    evidence_counts: dict[str, int] = {}
    category_counts: dict[str, int] = {}
    for f in findings:
        evidence_counts[f["evidence_type"] or "unknown"] = evidence_counts.get(f["evidence_type"] or "unknown", 0) + 1
        category_counts[f["category"]] = category_counts.get(f["category"], 0) + 1

    return {
        "report_version": REPORT_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "disclaimer": DISCLAIMER,
        "repository": {"owner": repo.owner, "name": repo.name, "url": repo.url,
                       "default_branch": repo.default_branch, "scanned_branch": scan.branch},
        "scan": {"id": scan.id, "config": scan.config, "status": scan.status, "ecosystem": scan.ecosystem,
                 "created_at": scan.created_at.isoformat() if scan.created_at else None,
                 "completed_at": scan.completed_at.isoformat() if scan.completed_at else None},
        "coverage": coverage,
        "dependency_summary": {
            "total": len(deps), "direct": direct, "transitive": len(deps) - direct,
            "production": production, "development": len(deps) - production,
            "lockfile": coverage.get("lockfile"), "resolved_versions": coverage.get("resolved_versions"),
        },
        "risk": {
            "score": scan.risk_score, "label": risk_service.risk_label(scan.risk_score),
            "formula": risk_service.RISK_FORMULA,
            "severity_counts": {s: sum(1 for f in findings if f["severity"] == s) for s in SEVERITIES},
            "evidence_counts": evidence_counts, "category_counts": category_counts,
        },
        "vulnerabilities": vulnerabilities,
        "vulnerability_findings": [f for f in findings if f["category"] == "vulnerability"],
        "supply_chain_findings": [f for f in findings if f["category"] != "vulnerability"],
        "graph_summary": graph,
        "remediation": _remediation(findings),
        "limitations": LIMITATIONS,
    }


# ------------------------------------------------------------------------ PDF
INK = colors.black
MID = colors.HexColor("#737373")
LINE = colors.HexColor("#a3a3a3")
SOFT = colors.HexColor("#f5f5f5")


def t(value, limit: int = 300) -> str:
    """Safe text for a Paragraph: converted to str, shortened and XML-escaped."""
    if value is None or value == "":
        return "-"
    if isinstance(value, (list, tuple)):
        value = ", ".join(str(v) for v in value)
    text = str(value)
    return escape(text[:limit] + ("..." if len(text) > limit else ""))


def render_pdf(report: dict) -> bytes:
    buffer = io.BytesIO()
    scan_id = report["scan"]["id"]
    doc = SimpleDocTemplate(
        buffer, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=18 * mm,
        bottomMargin=18 * mm, title=f"DepGuard report - scan {scan_id}", author="DepGuard",
    )
    ss = getSampleStyleSheet()
    body = ParagraphStyle("body", parent=ss["BodyText"], fontSize=9, leading=12, textColor=INK)
    small = ParagraphStyle("small", parent=body, fontSize=7.5, leading=10, textColor=MID)
    h1 = ParagraphStyle("h1", parent=ss["Title"], fontSize=20, leading=24, textColor=INK, alignment=0)
    h2 = ParagraphStyle("h2", parent=ss["Heading2"], fontSize=13, leading=16, textColor=INK, spaceBefore=14, spaceAfter=6)
    cell = ParagraphStyle("cell", parent=body, fontSize=8, leading=10)
    cell_bold = ParagraphStyle("cellb", parent=cell, fontName="Helvetica-Bold")
    cell_head = ParagraphStyle("cellh", parent=cell_bold, textColor=colors.white)

    def table(rows, widths, header=True, first_bold=False):
        data = []
        for r, row in enumerate(rows):
            styled = []
            for c, text in enumerate(row):
                style = cell_head if (header and r == 0) else cell_bold if (first_bold and c == 0) else cell
                styled.append(Paragraph(text, style))
            data.append(styled)
        tb = Table(data, colWidths=widths, repeatRows=1 if header else 0)
        style = [("GRID", (0, 0), (-1, -1), 0.5, LINE), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                 ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]
        if header:
            style.append(("BACKGROUND", (0, 0), (-1, 0), INK))
        elif first_bold:
            style.append(("BACKGROUND", (0, 0), (0, -1), SOFT))
        tb.setStyle(TableStyle(style))
        return tb

    def kv(pairs):
        return table([[t(k), t(v)] for k, v in pairs], [55 * mm, 119 * mm], header=False, first_bold=True)

    repo, scan, risk = report["repository"], report["scan"], report["risk"]
    deps, cov = report["dependency_summary"], report["coverage"]
    sec = cov.get("security") or {}
    reg = sec.get("registry") or {}
    story = [
        Paragraph("DepGuard dependency security report", h1),
        Paragraph(t(f"{repo['owner']}/{repo['name']}"), h2),
        Paragraph(t(report["disclaimer"], 600), small),
        Spacer(1, 6),
    ]

    story += [Paragraph("1. Repository and scan", h2), kv([
        ("Repository", repo["url"]), ("Scanned branch", repo["scanned_branch"]),
        ("Default branch", repo["default_branch"]), ("Scan id", scan["id"]),
        ("Scan configuration", scan["config"]), ("Scan started", scan["created_at"]),
        ("Scan completed", scan["completed_at"]), ("Report generated", report["generated_at"]),
    ])]

    story += [Paragraph("2. Scan coverage", h2), kv([
        ("Files analyzed", cov.get("files_used")), ("Lockfile used", cov.get("lockfile") or "none"),
        ("Exact versions resolved", cov.get("resolved_versions")),
        ("Unsupported files", [f"{u.get('file')} ({u.get('ecosystem')})" for u in cov.get("unsupported_files", [])] or "none"),
        ("Checks run", sec.get("checks_run")), ("Checks skipped", sec.get("checks_skipped") or "none"),
        ("Vulnerability check", sec.get("vulnerability_check")),
        ("Packages checked against OSV.dev", sec.get("vulnerability_checked_packages")),
        ("OSV lookups that failed", sec.get("osv_failed_packages")),
        ("Matches dropped by local version check", sec.get("dropped_by_local_verification")),
        ("Registry lookups checked / failed", f"{reg.get('checked', 0)} / {reg.get('failed', 0)}" if reg else "not run"),
    ])]
    for w in (cov.get("warnings") or [])[:10]:
        story.append(Paragraph(t("Note: " + w, 400), small))

    story += [Paragraph("3. Dependency summary", h2), kv([
        ("Total packages", deps["total"]), ("Direct", deps["direct"]), ("Transitive", deps["transitive"]),
        ("Production", deps["production"]), ("Development", deps["development"]),
    ])]

    sev = risk["severity_counts"]
    story += [Paragraph("4. Risk assessment", h2), kv([
        ("Overall risk score", f"{risk['score']} / 100" if risk["score"] is not None else "not scored"),
        ("Rating", risk["label"]),
        ("Findings by severity", f"critical {sev['critical']}, high {sev['high']}, medium {sev['medium']}, low {sev['low']}"),
        ("Findings by evidence type", ", ".join(f"{k}: {v}" for k, v in risk["evidence_counts"].items()) or "none"),
    ]), Paragraph(t(risk["formula"], 500), small),
        Paragraph("Application-defined assessment, not a guarantee of security. A low score means few known issues were found.", small)]

    vf = report["vulnerability_findings"]
    story.append(Paragraph(f"5. Vulnerability findings ({len(vf)})", h2))
    if not vf:
        story.append(Paragraph("No vulnerability findings were recorded. This means no advisory matched the checked versions, not that the project is safe.", body))
    else:
        rows = [["Severity", "Score", "Package", "Advisory", "Fixed in", "Confidence", "Path from root"]]
        for f in vf[:MAX_PDF_ROWS]:
            ev = f["evidence"] or {}
            rows.append([t(f["severity"]), t(f["risk_score"]), t(f"{f['package']}@{f['version']}", 80),
                         t(ev.get("cve_id") or ev.get("osv_id"), 40), t(ev.get("fixed_version") or "none listed", 30),
                         t(f["confidence"]), t(" > ".join(ev.get("path") or []) or "-", 200)])
        story.append(table(rows, [16 * mm, 12 * mm, 38 * mm, 30 * mm, 22 * mm, 20 * mm, 36 * mm]))
        if len(vf) > MAX_PDF_ROWS:
            story.append(Paragraph(f"Showing the {MAX_PDF_ROWS} most urgent of {len(vf)}. The JSON report contains all of them.", small))

    sf = report["supply_chain_findings"]
    story.append(Paragraph(f"6. Supply-chain and maintenance warnings ({len(sf)})", h2))
    if not sf:
        story.append(Paragraph("No supply-chain warnings were recorded by the checks that ran.", body))
    else:
        rows = [["Severity", "Evidence", "Category", "Package", "Finding"]]
        for f in sf[:MAX_PDF_ROWS]:
            rows.append([t(f["severity"]), t((f["evidence_type"] or "").replace("_", " ")),
                         t(f["category"].replace("_", " ")), t(f"{f['package']}@{f['version']}" if f["package"] else "whole project", 80),
                         t(f["title"], 160)])
        story.append(table(rows, [16 * mm, 24 * mm, 26 * mm, 38 * mm, 70 * mm]))
        if len(sf) > MAX_PDF_ROWS:
            story.append(Paragraph(f"Showing the {MAX_PDF_ROWS} most urgent of {len(sf)}. The JSON report contains all of them.", small))

    g = report["graph_summary"]
    story += [Paragraph("7. Dependency graph summary", h2), kv([
        ("Nodes (V)", g["nodes"]), ("Edges (E)", g["edges"]), ("Reachable from root", g["reachable_from_root"]),
        ("Maximum depth", g["max_depth"]), ("Leaf packages", g["leaf_nodes"]),
        ("Cycle detected (DFS)", "yes" if g["has_cycle"] else "no"),
    ])]

    story.append(Paragraph("8. Remediation recommendations", h2))
    if not report["remediation"]:
        story.append(Paragraph("No remediation actions: no findings were recorded.", body))
    for i, r in enumerate(report["remediation"], 1):
        story.append(Paragraph(t(f"{i}. [{r['severity']}] {r['package'] or 'whole project'}: {r['action']}", 500), body))

    story.append(Paragraph("9. Limitations", h2))
    for item in report["limitations"]:
        story.append(Paragraph(t("- " + item, 400), body))

    def footer(canvas, document):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(MID)
        canvas.drawString(18 * mm, 10 * mm, f"DepGuard report - scan {scan_id}")
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {document.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buffer.getvalue()
