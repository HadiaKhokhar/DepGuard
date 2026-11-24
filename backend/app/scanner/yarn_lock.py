"""Parser for yarn.lock: classic (v1, custom text format) and berry (v2+, YAML)."""
from dataclasses import dataclass

import yaml

from app.scanner.models import DeclaredDependency, ExtractionError, GraphBuilder

DEP_SECTIONS = ("dependencies", "optionalDependencies")


@dataclass
class _Entry:
    specs: list[str]
    name: str
    version: str
    source: str | None
    integrity: str | None
    deps: dict[str, str]


def _spec_name(spec: str) -> str:
    at = spec.find("@", 1)  # start at 1 so scoped names (@scope/pkg@^1) work
    return spec[:at] if at > 0 else spec


def _classic_entries(text: str) -> list[_Entry]:
    raw_entries: list[dict] = []
    current: dict | None = None
    section: str | None = None
    for raw in text.splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        line = raw.strip()
        if indent == 0:
            if not line.endswith(":"):
                raise ExtractionError("yarn.lock is malformed.")
            specs = [s.strip().strip('"') for s in line[:-1].split(",")]
            current = {"specs": specs, "deps": {}}
            raw_entries.append(current)
            section = None
        elif current is None:
            raise ExtractionError("yarn.lock is malformed.")
        elif indent == 2:
            if line.endswith(":"):
                section = line[:-1].strip('"')
            else:
                section = None
                key, _, value = line.partition(" ")
                current[key] = value.strip().strip('"')
        elif indent == 4 and section in DEP_SECTIONS:
            key, _, value = line.partition(" ")
            current["deps"][key.strip('"')] = value.strip().strip('"')

    entries = []
    for e in raw_entries:
        if e.get("version"):
            entries.append(
                _Entry(e["specs"], _spec_name(e["specs"][0]), e["version"],
                       e.get("resolved"), e.get("integrity"), e["deps"])
            )
    return entries


def _berry_entries(text: str) -> list[_Entry]:
    try:
        doc = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise ExtractionError("yarn.lock is not valid YAML.") from exc
    if not isinstance(doc, dict):
        raise ExtractionError("yarn.lock has an unexpected structure.")
    entries = []
    for key, value in doc.items():
        if key == "__metadata" or not isinstance(value, dict):
            continue
        resolution = str(value.get("resolution", ""))
        version = value.get("version")
        if version is None or "@workspace:" in resolution:
            continue
        specs = [s.strip().strip('"') for s in str(key).split(",")]
        checksum = value.get("checksum")
        raw_deps = value.get("dependencies") if isinstance(value.get("dependencies"), dict) else {}
        entries.append(
            _Entry(specs, _spec_name(specs[0]), str(version), None,
                   f"yarn-berry:{checksum}" if checksum else None,
                   {str(k): str(v) for k, v in raw_deps.items()})
        )
    return entries


def _lookup(index: dict[str, int], name: str, requested: str) -> int | None:
    for candidate in (f"{name}@{requested}", f"{name}@npm:{requested}"):
        if candidate in index:
            return index[candidate]
    return None


def parse_yarn_lock(text: str, declared: list[DeclaredDependency]) -> GraphBuilder:
    berry = "__metadata:" in text[:2000]
    entries = _berry_entries(text) if berry else _classic_entries(text)

    b = GraphBuilder()
    key_of: dict[int, str] = {}
    index: dict[str, int] = {}
    for i, e in enumerate(entries):
        key_of[i] = b.add_package(e.name, e.version, source=e.source, integrity=e.integrity)
        for spec in e.specs:
            index[spec] = i

    for i, e in enumerate(entries):
        for dep_name, requested in e.deps.items():
            j = _lookup(index, dep_name, requested)
            if j is not None:
                b.add_edge(key_of[i], key_of[j], requested)

    for d in declared:
        j = _lookup(index, d.name, d.requested)
        if j is not None:
            b.add_root(key_of[j], d.requested, d.scope)
        else:
            b.warn(f"Declared dependency '{d.name}' was not found in yarn.lock.")
    return b
