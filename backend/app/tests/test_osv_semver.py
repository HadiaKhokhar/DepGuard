import json

import httpx
import pytest

from app.scanner.semver import compare_versions, version_key
from app.services.osv_service import (
    OsvClient, OsvError, cvss3_score, fixed_version_for, parse_vuln, severity_of,
)


def raw_vuln(**over):
    base = {
        "id": "GHSA-aaaa-bbbb-cccc", "aliases": ["CVE-2021-0001"], "summary": "Prototype pollution",
        "database_specific": {"severity": "HIGH"},
        "affected": [{"package": {"ecosystem": "npm", "name": "lodash"},
                      "ranges": [{"type": "SEMVER", "events": [{"introduced": "0"}, {"fixed": "4.17.21"}]}]}],
        "references": [{"type": "ADVISORY", "url": "https://example.org/a"}, {"type": "WEB", "url": "ftp://x"}],
        "published": "2021-01-01T00:00:00Z", "modified": "2021-02-01T00:00:00Z",
    }
    base.update(over)
    return base


def entry(events=None, versions=None, rtype="SEMVER"):
    e = {"package": {"ecosystem": "npm", "name": "p"}}
    if events is not None:
        e["ranges"] = [{"type": rtype, "events": events}]
    if versions is not None:
        e["versions"] = versions
    return e


def match(version, *entries):
    return parse_vuln({"id": "X-1", "affected": list(entries)}, "p", version).match


# ---------------------------------------------------------------- semver
@pytest.mark.parametrize("a,b,expected", [
    ("1.0.0", "1.0.1", -1), ("1.9.0", "1.10.0", -1), ("2.0.0", "1.99.99", 1), ("1.0.0", "1.0.0", 0),
    ("1.0.0-beta.1", "1.0.0", -1), ("1.0.0-alpha", "1.0.0-alpha.1", -1),
    ("1.0.0-alpha.2", "1.0.0-alpha.10", -1), ("1.0.0-alpha", "1.0.0-beta", -1), ("v1.2", "1.2.0", 0),
])
def test_compare_versions(a, b, expected):
    assert compare_versions(a, b) == expected


def test_non_versions_return_none():
    assert version_key("git+https://x") is None and version_key(None) is None
    assert compare_versions("^1.0.0", "1.0.0") is None


# ---------------------------------------------------------------- matching
def test_matching_against_ranges():
    r = raw_vuln()
    assert parse_vuln(r, "lodash", "4.17.20").match == "confirmed"
    assert parse_vuln(r, "lodash", "3.0.0").match == "confirmed"
    assert parse_vuln(r, "lodash", "4.17.21").match == "not_affected"
    assert parse_vuln(r, "lodash", "5.0.0").match == "not_affected"


def test_multiple_intervals_and_last_affected():
    e = entry([{"introduced": "1.0.0"}, {"fixed": "2.0.0"}, {"introduced": "3.0.0"}, {"fixed": "3.1.0"}])
    assert match("1.5.0", e) == "confirmed" and match("2.5.0", e) == "not_affected"
    assert match("3.0.5", e) == "confirmed" and match("0.9.0", e) == "not_affected"
    last = entry([{"introduced": "0"}, {"last_affected": "1.5.0"}])
    assert match("1.5.0", last) == "confirmed" and match("1.5.1", last) == "not_affected"
    open_ended = entry([{"introduced": "2.0.0"}])
    assert match("9.9.9", open_ended) == "confirmed" and match("1.0.0", open_ended) == "not_affected"


def test_explicit_versions_and_unverifiable_ranges():
    assert match("1.2.3", entry(versions=["1.2.3"])) == "confirmed"
    assert match("1.2.4", entry(versions=["1.2.3"])) == "not_affected"
    assert match("1.0.0", entry([{"introduced": "abc123"}], rtype="GIT")) == "unverified"
    assert match("1.0.0") == "unverified"            # no affected entries for this package


def test_other_package_names_are_ignored():
    other = {"package": {"ecosystem": "npm", "name": "other"}, "versions": ["1.0.0"]}
    assert parse_vuln({"id": "X", "affected": [other]}, "p", "1.0.0").match == "unverified"


def test_fixed_version_picks_smallest_greater_than_installed():
    e = entry([{"introduced": "1.0.0"}, {"fixed": "1.5.0"}, {"introduced": "2.0.0"}, {"fixed": "2.3.0"}])
    assert fixed_version_for("1.2.0", [e]) == "1.5.0"
    assert fixed_version_for("2.1.0", [e]) == "2.3.0"
    assert fixed_version_for("3.0.0", [e]) is None
    assert parse_vuln(raw_vuln(), "lodash", "4.17.20").fixed_version == "4.17.21"


# ---------------------------------------------------------------- severity
def test_cvss_known_values():
    assert cvss3_score("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H") == 9.8
    assert cvss3_score("CVSS:3.1/AV:N/AC:L/PR:N/UI:R/S:C/C:L/I:L/A:N") == 6.1
    assert cvss3_score("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:N") == 0.0
    assert cvss3_score("garbage") is None and cvss3_score("CVSS:3.1/AV:X") is None


def test_severity_sources():
    assert severity_of({"database_specific": {"severity": "MODERATE"}}) == ("medium", None, "advisory_label")
    vector = {"severity": [{"type": "CVSS_V3", "score": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"}]}
    assert severity_of(vector) == ("critical", 9.8, "cvss_v3")
    assert severity_of({}) == ("unknown", None, "none")
    assert severity_of({"database_specific": "weird"})[0] == "unknown"


def test_parse_vuln_fields():
    pv = parse_vuln(raw_vuln(), "lodash", "4.17.20")
    assert pv.cve_id == "CVE-2021-0001" and pv.severity == "high" and pv.is_malicious is False
    assert len(pv.references) == 1                       # the ftp:// link is dropped
    assert pv.published.year == 2021
    assert parse_vuln(raw_vuln(id="MAL-2024-1"), "lodash", "1.0.0").is_malicious is True
    assert parse_vuln(raw_vuln(withdrawn="2022-01-01T00:00:00Z"), "lodash", "1.0.0").withdrawn is True


# ---------------------------------------------------------------- client (mocked HTTP)
def make_client(handler):
    return OsvClient(transport=httpx.MockTransport(handler), sleep=lambda s: None)


def test_query_batch_returns_ids_per_package():
    def handler(request):
        body = json.loads(request.content)
        results = [
            {"vulns": [{"id": "GHSA-aaaa-bbbb-cccc"}]} if q["package"]["name"] == "lodash" else {}
            for q in body["queries"]
        ]
        return httpx.Response(200, json={"results": results})

    out = make_client(handler).query_batch([("lodash", "4.17.20"), ("left-pad", "1.3.0")])
    assert out == [["GHSA-aaaa-bbbb-cccc"], []]


def test_query_batch_failure_gives_none_after_retries():
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(503)

    assert make_client(handler).query_batch([("a", "1.0.0")]) == [None]
    assert len(calls) == 3                               # first try + 2 retries


def test_query_batch_malformed_response():
    client = make_client(lambda r: httpx.Response(200, json={"results": "nope"}))
    assert client.query_batch([("a", "1.0.0")]) == [None]


def test_get_vuln_errors_and_cache():
    calls = []

    def handler(request):
        calls.append(request.url.path)
        return httpx.Response(200, json=raw_vuln()) if "GHSA-aaaa" in request.url.path else httpx.Response(404)

    client = make_client(handler)
    assert client.get_vuln("GHSA-aaaa-bbbb-cccc")["id"] == "GHSA-aaaa-bbbb-cccc"
    client.get_vuln("GHSA-aaaa-bbbb-cccc")
    assert len(calls) == 1                               # cached
    with pytest.raises(OsvError):
        client.get_vuln("GHSA-zzzz-zzzz-zzzz")
    with pytest.raises(OsvError):
        client.get_vuln("../../etc/passwd")
    fetched = client.fetch_many(["GHSA-aaaa-bbbb-cccc", "GHSA-zzzz-zzzz-zzzz"])
    assert fetched["GHSA-aaaa-bbbb-cccc"] is not None and fetched["GHSA-zzzz-zzzz-zzzz"] is None
