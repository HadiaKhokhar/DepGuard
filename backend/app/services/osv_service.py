"""OSV.dev client plus advisory parsing, severity and version matching.

OSV is free and needs no key. Flow:
  1. POST /v1/querybatch  -> for each (package, version): the IDs of advisories that match
  2. GET  /v1/vulns/{id}  -> full advisory (summary, severity, affected ranges, fixes)
  3. parse_vuln() re-checks the installed version against the advisory's own ranges.
"""
from __future__ import annotations

import math
import re
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime

import httpx

from app.scanner.semver import version_key

OSV_BASE = "https://api.osv.dev"
BATCH_SIZE = 500
DETAIL_WORKERS = 6
MAX_RETRIES = 2
ID_RE = re.compile(r"^[A-Za-z0-9._:-]{3,100}$")
TIMEOUT = httpx.Timeout(20.0, connect=5.0)
LABELS = {"CRITICAL": "critical", "HIGH": "high", "MODERATE": "medium", "MEDIUM": "medium", "LOW": "low"}
USABLE_RANGE_TYPES = ("SEMVER", "ECOSYSTEM")


class OsvError(Exception):
    """Message is safe to show to the user."""


class OsvNotFound(OsvError):
    pass


class OsvClient:
    def __init__(self, transport: httpx.BaseTransport | None = None, sleep=time.sleep) -> None:
        self._client = httpx.Client(
            base_url=OSV_BASE, timeout=TIMEOUT, follow_redirects=False, transport=transport,
            headers={"User-Agent": "DepGuard-Scanner"},
        )
        self._sleep = sleep
        self._cache: dict[str, dict] = {}
        self.paginated_results = 0   # queries whose result list OSV split into pages (not followed)

    def close(self) -> None:
        self._client.close()

    def _request(self, method: str, url: str, **kwargs) -> dict:
        reason = "unknown"
        for attempt in range(MAX_RETRIES + 1):
            try:
                response = self._client.request(method, url, **kwargs)
            except httpx.HTTPError:
                reason = "network error or timeout"
            else:
                if response.status_code == 200:
                    try:
                        data = response.json()
                    except ValueError:
                        raise OsvError("OSV returned an unreadable response.")
                    if not isinstance(data, dict):
                        raise OsvError("OSV returned an unexpected response.")
                    return data
                if response.status_code == 404:
                    raise OsvNotFound("Advisory not found.")
                if response.status_code not in (429, 500, 502, 503, 504):
                    raise OsvError(f"OSV returned HTTP {response.status_code}.")
                reason = f"HTTP {response.status_code}"
            if attempt < MAX_RETRIES:
                self._sleep(2 ** attempt)
        raise OsvError(f"OSV request failed ({reason}).")

    def query_batch(self, packages: list[tuple[str, str]]) -> list[list[str] | None]:
        """One entry per package: list of advisory IDs, or None if that chunk failed."""
        results: list[list[str] | None] = []
        for start in range(0, len(packages), BATCH_SIZE):
            chunk = packages[start:start + BATCH_SIZE]
            body = {"queries": [
                {"package": {"name": name, "ecosystem": "npm"}, "version": version}
                for name, version in chunk
            ]}
            try:
                data = self._request("POST", "/v1/querybatch", json=body)
                raw = data.get("results")
                if not isinstance(raw, list) or len(raw) != len(chunk):
                    raise OsvError("OSV returned a malformed batch response.")
                for item in raw:
                    item = item if isinstance(item, dict) else {}
                    if item.get("next_page_token"):
                        self.paginated_results += 1
                    ids = [
                        v["id"] for v in (item.get("vulns") or [])
                        if isinstance(v, dict) and isinstance(v.get("id"), str) and ID_RE.match(v["id"])
                    ]
                    results.append(ids)
            except OsvError:
                results.extend([None] * len(chunk))
        return results

    def get_vuln(self, vuln_id: str) -> dict:
        if not ID_RE.match(vuln_id):
            raise OsvError("Invalid advisory id.")
        if vuln_id not in self._cache:
            self._cache[vuln_id] = self._request("GET", f"/v1/vulns/{vuln_id}")
        return self._cache[vuln_id]

    def fetch_many(self, ids: list[str]) -> dict[str, dict | None]:
        def one(vuln_id: str):
            try:
                return self.get_vuln(vuln_id)
            except OsvError:
                return None

        with ThreadPoolExecutor(max_workers=DETAIL_WORKERS) as pool:
            return dict(zip(ids, pool.map(one, ids)))


# ---------------------------------------------------------------- CVSS v3 score
def _roundup(x: float) -> float:
    i = round(x * 100000)
    return i / 100000 if i % 10000 == 0 else (math.floor(i / 10000) + 1) / 10


def cvss3_score(vector: str) -> float | None:
    """Base score from a CVSS v3.x vector string (FIRST.org formula). None if unparsable."""
    if not isinstance(vector, str) or not vector.startswith("CVSS:3"):
        return None
    try:
        m = dict(p.split(":", 1) for p in vector.split("/")[1:])
        changed = m["S"] == "C"
        av = {"N": 0.85, "A": 0.62, "L": 0.55, "P": 0.2}[m["AV"]]
        ac = {"L": 0.77, "H": 0.44}[m["AC"]]
        pr = {"N": 0.85, "L": 0.68 if changed else 0.62, "H": 0.5 if changed else 0.27}[m["PR"]]
        ui = {"N": 0.85, "R": 0.62}[m["UI"]]
        cia = {"H": 0.56, "L": 0.22, "N": 0.0}
        c, i, a = cia[m["C"]], cia[m["I"]], cia[m["A"]]
    except (KeyError, ValueError):
        return None
    iss = 1 - (1 - c) * (1 - i) * (1 - a)
    impact = 7.52 * (iss - 0.029) - 3.25 * (iss - 0.02) ** 15 if changed else 6.42 * iss
    if impact <= 0:
        return 0.0
    exploitability = 8.22 * av * ac * pr * ui
    total = min(1.08 * (impact + exploitability), 10) if changed else min(impact + exploitability, 10)
    return _roundup(total)


def label_for_score(score: float) -> str:
    if score >= 9.0:
        return "critical"
    if score >= 7.0:
        return "high"
    if score >= 4.0:
        return "medium"
    return "low"


def severity_of(raw: dict) -> tuple[str, float | None, str]:
    """(severity, cvss score, where the severity came from)."""
    score = None
    for entry in raw.get("severity") or []:
        if isinstance(entry, dict) and entry.get("type") == "CVSS_V3":
            score = cvss3_score(entry.get("score"))
            if score is not None:
                break
    specific = raw.get("database_specific")
    label = specific.get("severity") if isinstance(specific, dict) else None
    if isinstance(label, str) and label.upper() in LABELS:
        return LABELS[label.upper()], score, "advisory_label"
    if score is not None:
        return label_for_score(score), score, "cvss_v3"
    return "unknown", None, "none"


# ---------------------------------------------------------------- version matching
def _intervals(events) -> list[tuple] | None:
    """Turns OSV events into (low, high, high_inclusive) intervals. None if a version is unparsable."""
    parsed = []
    for ev in events or []:
        if not isinstance(ev, dict):
            continue
        for kind in ("introduced", "fixed", "last_affected"):
            if kind in ev:
                value = ev[kind]
                key = () if (kind == "introduced" and value == "0") else version_key(value)
                if key is None:
                    return None
                parsed.append((key, kind))
    parsed.sort(key=lambda p: (p[0], 0 if p[1] == "introduced" else 1))
    intervals, start = [], None
    for key, kind in parsed:
        if kind == "introduced":
            start = key if start is None else min(start, key)
        elif start is not None:
            intervals.append((start, key, kind == "last_affected"))
            start = None
    if start is not None:
        intervals.append((start, None, False))
    return intervals


def _in_ranges(vk, ranges) -> bool | None:
    """True/False when a usable range decides it, None when it cannot be decided locally."""
    if vk is None:
        return None
    usable = False
    for rng in ranges or []:
        if not isinstance(rng, dict) or rng.get("type") not in USABLE_RANGE_TYPES:
            continue
        intervals = _intervals(rng.get("events"))
        if intervals is None:
            continue
        usable = True
        for low, high, inclusive in intervals:
            if vk >= low and (high is None or (vk <= high if inclusive else vk < high)):
                return True
    return False if usable else None


def match_status(version: str, entries: list[dict]) -> str:
    """'confirmed' | 'unverified' | 'not_affected' using the advisory's own data."""
    if not entries:
        return "unverified"
    vk = version_key(version)
    results = []
    for entry in entries:
        listed = entry.get("versions") or []
        if version in listed:
            return "confirmed"
        result = _in_ranges(vk, entry.get("ranges"))
        if result is None and listed:
            result = False          # the explicit version list is exhaustive
        results.append(result)
    if any(r is True for r in results):
        return "confirmed"
    if any(r is None for r in results):
        return "unverified"
    return "not_affected"


def fixed_version_for(version: str, entries: list[dict]) -> str | None:
    """Smallest 'fixed' version greater than the installed one."""
    vk = version_key(version)
    best, best_key = None, None
    for entry in entries:
        for rng in entry.get("ranges") or []:
            if not isinstance(rng, dict) or rng.get("type") not in USABLE_RANGE_TYPES:
                continue
            for ev in rng.get("events") or []:
                if isinstance(ev, dict) and "fixed" in ev:
                    key = version_key(ev["fixed"])
                    if key is None or (vk is not None and key <= vk):
                        continue
                    if best_key is None or key < best_key:
                        best, best_key = ev["fixed"], key
    return best


# ---------------------------------------------------------------- parsed advisory
@dataclass
class ParsedVuln:
    osv_id: str
    cve_id: str | None = None
    aliases: list[str] = field(default_factory=list)
    summary: str | None = None
    details: str | None = None
    severity: str = "unknown"
    cvss_score: float | None = None
    severity_source: str = "none"
    fixed_version: str | None = None
    affected: list = field(default_factory=list)
    references: list = field(default_factory=list)
    is_malicious: bool = False
    withdrawn: bool = False
    published: datetime | None = None
    modified: datetime | None = None
    match: str = "unverified"   # confirmed | unverified | not_affected | details_unavailable


def _dt(value) -> datetime | None:
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")) if isinstance(value, str) else None
    except ValueError:
        return None


def unavailable_vuln(vuln_id: str) -> ParsedVuln:
    """OSV reported this advisory id but its details could not be downloaded."""
    return ParsedVuln(osv_id=vuln_id, cve_id=vuln_id if vuln_id.startswith("CVE-") else None,
                      is_malicious=vuln_id.startswith("MAL-"), match="details_unavailable")


def parse_vuln(raw: dict, name: str, version: str) -> ParsedVuln:
    vuln_id = str(raw.get("id"))
    aliases = [a for a in (raw.get("aliases") or []) if isinstance(a, str)]
    entries = []
    for item in raw.get("affected") or []:
        pkg = item.get("package") if isinstance(item, dict) else None
        if isinstance(pkg, dict) and pkg.get("ecosystem") == "npm" and pkg.get("name") == name:
            entries.append(item)
    severity, score, source = severity_of(raw)
    references = [
        {"type": r.get("type"), "url": r["url"]}
        for r in (raw.get("references") or [])
        if isinstance(r, dict) and isinstance(r.get("url"), str) and r["url"].startswith(("http://", "https://"))
    ][:20]
    details = raw.get("details")
    return ParsedVuln(
        osv_id=vuln_id,
        cve_id=next((a for a in [vuln_id, *aliases] if a.startswith("CVE-")), None),
        aliases=aliases,
        summary=raw.get("summary") if isinstance(raw.get("summary"), str) else None,
        details=details[:4000] if isinstance(details, str) else None,
        severity=severity, cvss_score=score, severity_source=source,
        fixed_version=fixed_version_for(version, entries),
        affected=[{"ranges": e.get("ranges"), "versions": (e.get("versions") or [])[:50]} for e in entries],
        references=references,
        is_malicious=vuln_id.startswith("MAL-"),
        withdrawn=bool(raw.get("withdrawn")),
        published=_dt(raw.get("published")), modified=_dt(raw.get("modified")),
        match=match_status(version, entries),
    )
