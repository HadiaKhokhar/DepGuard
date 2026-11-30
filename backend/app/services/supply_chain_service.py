"""Supply-chain checks. Every function here is PURE (no network, no database).

Each check returns "candidates": findings before scoring. Every candidate says what kind
of evidence backs it:
    confirmed        a fact from an authoritative source (advisory, registry)
    heuristic        a warning sign that can have an innocent explanation
    missing_evidence something we could not find; absence is NOT proof of a problem
"""
from __future__ import annotations

import re
from urllib.parse import urlsplit

from app.scanner.semver import compare_versions, major_of
from app.services.registry_service import STANDARD_HOSTS, RegistryMeta


def make_candidate(dep, category, subtype, evidence_type, confidence, title, explanation,
                   remediation, fix_available=None, evidence=None, dedupe=None, **extra) -> dict:
    key = dedupe or f"{category}:{subtype}:{dep.package_key if dep is not None else 'scan'}"
    ev = {"subtype": subtype, "evidence_type": evidence_type, "title": title, "dedupe_key": key}
    ev.update(evidence or {})
    return {
        "dep": dep, "category": category, "subtype": subtype, "confidence": confidence,
        "is_confirmed": evidence_type == "confirmed", "explanation": explanation,
        "remediation": remediation, "fix_available": fix_available, "evidence": ev, **extra,
    }


def uses_standard_registry(dep) -> bool:
    if not dep.source:
        return True            # lockfile omits the URL (pnpm does): default registry
    try:
        parts = urlsplit(dep.source)
    except ValueError:
        return False
    return parts.scheme.lower() == "https" and (parts.hostname or "").lower() in STANDARD_HOSTS


# ------------------------------------------------------------------ source
def analyze_source(dep) -> list[dict]:
    if not dep.source:
        return []
    try:
        parts = urlsplit(dep.source)
    except ValueError:
        parts = None
    scheme = parts.scheme.lower() if parts else ""
    host = (parts.hostname or "").lower() if parts else ""
    if scheme == "https" and host in STANDARD_HOSTS:
        return []
    if scheme == "http":
        return [make_candidate(
            dep, "source", "source_insecure", "heuristic", "medium",
            "Package downloaded over plain HTTP",
            f"{dep.name}@{dep.resolved_version} is fetched over unencrypted HTTP, so the download could be altered in transit.",
            "Switch the lockfile entry to an https registry URL and regenerate the lockfile.",
            evidence={"source": dep.source[:300]},
        )]
    return [make_candidate(
        dep, "source", "source_nonstandard", "heuristic", "low",
        "Package from a non-standard source",
        f"{dep.name}@{dep.resolved_version} is not resolved from the public npm registry (host: {host or 'unknown'}). "
        "This can be a legitimate private registry or git dependency; DepGuard cannot tell which.",
        "Confirm the source is intentional and trusted. Prefer pinned registry releases over raw git or tarball URLs.",
        evidence={"source": dep.source[:300], "host": host or None},
    )]


# ------------------------------------------------------------------ integrity
_ALGOS = {"sha512", "sha384", "sha256", "sha1"}


def analyze_integrity(dep) -> list[dict]:
    """Call only when a lockfile exists and the package has a resolved version."""
    value = dep.integrity
    if not value:
        return [make_candidate(
            dep, "integrity", "integrity_missing", "missing_evidence", "medium",
            "No integrity hash in the lockfile",
            f"The lockfile has no integrity hash for {dep.name}@{dep.resolved_version}, so a changed download could go unnoticed. "
            "A hash would show the file matches the lockfile; it would not prove the package is safe.",
            "Regenerate the lockfile with a current package manager version so integrity hashes are recorded.",
        )]
    if value.startswith("yarn-berry:"):
        return []              # Yarn berry checksum, not an SRI string
    algo = value.split("-", 1)[0] if "-" in value else None
    if algo == "sha1" or algo not in _ALGOS:
        why = "uses the weak SHA-1 algorithm" if algo == "sha1" else "is in an unrecognized format"
        return [make_candidate(
            dep, "integrity", "integrity_weak", "heuristic", "medium",
            "Weak or unrecognized integrity hash",
            f"The integrity value for {dep.name}@{dep.resolved_version} {why}.",
            "Regenerate the lockfile so it records SHA-512 integrity values.",
            evidence={"integrity": value[:80]},
        )]
    return []


def no_lockfile_candidate() -> dict:
    return make_candidate(
        None, "integrity", "no_lockfile", "missing_evidence", "high",
        "No supported lockfile",
        "Without a lockfile, installs are not reproducible and exact versions cannot be established, "
        "so vulnerability matching was not possible. This is missing evidence, not proof of a problem.",
        "Commit package-lock.json, pnpm-lock.yaml or yarn.lock and scan again.",
        dedupe="integrity:no_lockfile",
    )


def bulk_candidate(subtype: str, candidates: list[dict]) -> dict:
    """Collapses many identical per-package findings into one summary finding."""
    names = [c["dep"].name for c in candidates]
    first = candidates[0]
    return make_candidate(
        None, first["category"], subtype, first["evidence"]["evidence_type"], first["confidence"],
        first["evidence"]["title"] + f" ({len(names)} packages)",
        f"{len(names)} packages share this issue: {first['explanation'].split(',')[0]}. Examples: {', '.join(names[:10])}.",
        first["remediation"],
        evidence={"count": len(names), "packages": names[:50]},
        dedupe=f"{first['category']}:{subtype}:bulk",
    )


# ------------------------------------------------------------------ registry metadata
def analyze_registry(dep, meta: RegistryMeta) -> tuple[list[dict], dict]:
    """Returns (candidates, info stored on the dependency)."""
    out: list[dict] = []
    provenance = "unverified" if meta.has_attestation else "missing"
    info = {
        "provenance": provenance,
        "provenance_note": (
            "An attestation is published for this version. DepGuard has not cryptographically verified it."
            if meta.has_attestation else "The registry lists no provenance attestation for this version."
        ),
        "registry_signature_present": meta.has_signature,
        "deprecation_message": meta.deprecated_message,
    }
    latest_ok = bool(meta.latest_version) and not meta.latest_deprecated

    if meta.deprecated:
        out.append(make_candidate(
            dep, "deprecated", "deprecated", "confirmed", "high", "Deprecated package version",
            f"The npm registry marks {dep.name}@{dep.resolved_version} as deprecated"
            + (f": {meta.deprecated_message}" if meta.deprecated_message else "."),
            f"Move to {meta.latest_version}." if latest_ok else "Check the package page for a recommended replacement.",
            fix_available=latest_ok,
            evidence={"message": meta.deprecated_message, "latest_version": meta.latest_version},
        ))

    if dep.is_direct and meta.latest_version and compare_versions(dep.resolved_version, meta.latest_version) == -1:
        behind_major = (major_of(meta.latest_version) or 0) > (major_of(dep.resolved_version) or 0)
        out.append(make_candidate(
            dep, "outdated", "outdated_major" if behind_major else "outdated", "confirmed", "high",
            "Newer major version available" if behind_major else "Newer version available",
            f"{dep.name} is at {dep.resolved_version}; the registry's latest is {meta.latest_version}. "
            "Compatibility with your code was not checked.",
            f"Read the release notes and consider upgrading to {meta.latest_version}.",
            fix_available=True,
            evidence={"installed_version": dep.resolved_version, "latest_version": meta.latest_version,
                      "behind_major": behind_major},
        ))

    lock, reg = dep.integrity or "", meta.integrity or ""
    if lock.startswith("sha512-") and reg.startswith("sha512-") and lock != reg:
        out.append(make_candidate(
            dep, "integrity", "integrity_mismatch", "confirmed", "high",
            "Lockfile hash differs from the registry's",
            f"The lockfile integrity hash for {dep.name}@{dep.resolved_version} does not match the registry's current hash. "
            "Causes range from a republished package or an edited lockfile to tampering; DepGuard cannot tell which.",
            "Delete the lockfile entry, reinstall, and compare. Investigate how the lockfile was changed.",
            evidence={"lockfile_integrity": lock[:100], "registry_integrity": reg[:100]},
        ))

    if dep.is_direct and not meta.has_attestation:
        out.append(make_candidate(
            dep, "provenance", "provenance_missing", "missing_evidence", "medium",
            "No provenance attestation",
            f"The registry lists no provenance attestation for {dep.name}@{dep.resolved_version}. "
            "Many legitimate packages publish none; this is missing evidence, not a sign of compromise.",
            "Prefer packages published with npm provenance where practical.",
            evidence={"registry_signature_present": meta.has_signature},
        ))
    return out, info


# ------------------------------------------------------------------ license
def _is_copyleft(text: str) -> bool:
    cleaned = re.sub(r"[()]", " ", text.upper())
    alternatives = [a.strip() for a in re.split(r"\bOR\b", cleaned) if a.strip()]
    if not alternatives:
        return False
    return all(re.search(r"(?<![A-Z])(AGPL|GPL|SSPL)", alt) for alt in alternatives)


def analyze_license(dep, registry_checked: bool) -> list[dict]:
    text = (dep.license or "").strip()
    note = "This is informational policy guidance, not legal advice."
    if not text or text.upper() in {"UNLICENSED", "NONE"} or text.upper().startswith("SEE LICENSE"):
        if not text and not registry_checked:
            return []          # no evidence either way
        return [make_candidate(
            dep, "license", "license_missing", "missing_evidence", "medium", "License missing or unclear",
            f"No clear license was found for {dep.name}@{dep.resolved_version}. {note}",
            "Check the package repository for its license terms before relying on it.",
            evidence={"license": text or None},
        )]
    if _is_copyleft(text):
        return [make_candidate(
            dep, "license", "license_copyleft", "heuristic", "medium", "Strong copyleft license",
            f"{dep.name} is licensed {text}. Some organizations restrict copyleft licenses in proprietary software. {note}",
            "Check your organization's license policy.",
            evidence={"license": text},
        )]
    return []
