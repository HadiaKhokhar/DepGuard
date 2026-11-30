"""Read-only client for the PUBLIC npm registry (free, no key).

Two small requests per package:
  GET /{name}/latest     -> newest version and whether it is deprecated
  GET /{name}/{version}  -> the installed version: deprecation, license, integrity,
                            registry signature, provenance attestation
Names and versions are validated before use, so nothing user-controlled reaches the URL.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass

import httpx

REGISTRY_BASE = "https://registry.npmjs.org"
STANDARD_HOSTS = {"registry.npmjs.org", "registry.yarnpkg.com"}
NAME_RE = re.compile(r"^(?:@[A-Za-z0-9][A-Za-z0-9._~-]*/)?[A-Za-z0-9][A-Za-z0-9._~-]*$")
VERSION_RE = re.compile(r"^[0-9A-Za-z.+-]{1,64}$")
MAX_BYTES = 2 * 1024 * 1024
TIMEOUT = httpx.Timeout(10.0, connect=5.0)


class RegistryError(Exception):
    """Message is safe to show."""


@dataclass
class RegistryMeta:
    found: bool
    version_found: bool = False
    latest_version: str | None = None
    latest_deprecated: bool = False
    deprecated: bool = False
    deprecated_message: str | None = None
    license: str | None = None
    integrity: str | None = None
    has_attestation: bool = False
    has_signature: bool = False


def _license(doc: dict) -> str | None:
    value = doc.get("license")
    if isinstance(value, str) and value.strip():
        return value.strip()
    if isinstance(value, dict) and isinstance(value.get("type"), str):
        return value["type"].strip()
    legacy = doc.get("licenses")
    if isinstance(legacy, list):
        types = [x.get("type") for x in legacy if isinstance(x, dict) and isinstance(x.get("type"), str)]
        if types:
            return " OR ".join(types)
    return None


class NpmRegistryClient:
    def __init__(self, transport: httpx.BaseTransport | None = None, sleep=time.sleep) -> None:
        self._client = httpx.Client(
            base_url=REGISTRY_BASE, timeout=TIMEOUT, follow_redirects=False, transport=transport,
            headers={"User-Agent": "DepGuard-Scanner", "Accept": "application/json"},
        )
        self._sleep = sleep

    def close(self) -> None:
        self._client.close()

    def _get(self, path: str) -> dict | None:
        reason = "unknown"
        for attempt in range(2):
            try:
                response = self._client.get(path)
            except httpx.HTTPError:
                reason = "network error or timeout"
            else:
                if response.status_code == 404:
                    return None
                if response.status_code == 200:
                    if len(response.content) > MAX_BYTES:
                        raise RegistryError("Registry response too large.")
                    try:
                        data = response.json()
                    except ValueError:
                        raise RegistryError("Unreadable registry response.")
                    if not isinstance(data, dict):
                        raise RegistryError("Unexpected registry response.")
                    return data
                if response.status_code not in (429, 500, 502, 503, 504):
                    raise RegistryError(f"Registry returned HTTP {response.status_code}.")
                reason = f"HTTP {response.status_code}"
            if attempt == 0:
                self._sleep(1)
        raise RegistryError(f"Registry request failed ({reason}).")

    def fetch_meta(self, name: str, version: str) -> RegistryMeta:
        if not NAME_RE.match(name) or not VERSION_RE.match(version):
            return RegistryMeta(found=False)
        encoded = name.replace("/", "%2F")
        latest = self._get(f"/{encoded}/latest")
        if latest is None:
            return RegistryMeta(found=False)
        meta = RegistryMeta(
            found=True,
            latest_version=latest.get("version") if isinstance(latest.get("version"), str) else None,
            latest_deprecated=bool(latest.get("deprecated")),
        )
        installed = self._get(f"/{encoded}/{version}")
        if installed is not None:
            meta.version_found = True
            deprecated = installed.get("deprecated")
            meta.deprecated = bool(deprecated)
            meta.deprecated_message = deprecated[:300] if isinstance(deprecated, str) else None
            meta.license = _license(installed)
            dist = installed.get("dist") if isinstance(installed.get("dist"), dict) else {}
            meta.integrity = dist.get("integrity") if isinstance(dist.get("integrity"), str) else None
            meta.has_attestation = isinstance(dist.get("attestations"), dict)
            meta.has_signature = bool(dist.get("signatures"))
        return meta
