"""Parser for pnpm-lock.yaml (lockfile versions 5, 6 and 9).

Key formats:
  v5:  /name/1.0.0   (peer suffix with "_")
  v6:  /name@1.0.0(peer@2.0.0)
  v9:  name@1.0.0    (metadata in "packages", relationships in "snapshots")
YAML is parsed with safe_load, which cannot construct arbitrary Python objects.
pnpm does not store the requested range per edge, so edge ranges are None.
"""
import yaml

from app.scanner.models import DeclaredDependency, ExtractionError, GraphBuilder


def _s(value) -> str | None:
    return value if isinstance(value, str) else None


def _major(value) -> int:
    try:
        return int(str(value).strip("'\"").split(".")[0])
    except ValueError:
        return 9


def _split_key(key, major: int) -> tuple[str, str]:
    k = str(key).strip().strip("'\"").lstrip("/")
    if major < 6:
        name, _, version = k.rpartition("/")
        return name, version.split("_")[0]
    k = k.split("(")[0]
    idx = k.rfind("@")
    if idx <= 0:
        return k, ""
    return k[:idx], k[idx + 1:]


def _clean_version(value, major: int) -> str | None:
    v = str(value).strip().split("(")[0]
    if major < 6:
        v = v.split("_")[0]
    return v if v[:1].isdigit() else None


def parse_pnpm_lock(text: str, declared: list[DeclaredDependency]) -> GraphBuilder:
    try:
        doc = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise ExtractionError("pnpm-lock.yaml is not valid YAML.") from exc
    if not isinstance(doc, dict):
        raise ExtractionError("pnpm-lock.yaml has an unexpected structure.")

    major = _major(doc.get("lockfileVersion"))
    packages = doc.get("packages") if isinstance(doc.get("packages"), dict) else {}
    snapshots = doc.get("snapshots") if isinstance(doc.get("snapshots"), dict) else {}
    nodes = snapshots or packages  # v9 keeps relationships in "snapshots"

    meta: dict[tuple[str, str], dict] = {}
    for raw_key, info in packages.items():
        meta[_split_key(raw_key, major)] = info if isinstance(info, dict) else {}

    b = GraphBuilder()
    keymap: dict[tuple[str, str], str] = {}
    skipped = 0
    for raw_key, info in nodes.items():
        name, version = _split_key(raw_key, major)
        if not name or not version[:1].isdigit():
            skipped += 1  # git/tarball/link packages: no registry version to check
            continue
        info = info if isinstance(info, dict) else {}
        m = meta.get((name, version)) or info
        resolution = m.get("resolution") if isinstance(m.get("resolution"), dict) else {}
        keymap[(name, version)] = b.add_package(
            name, version, source=_s(resolution.get("tarball")), integrity=_s(resolution.get("integrity"))
        )

    for raw_key, info in nodes.items():
        parent = keymap.get(_split_key(raw_key, major))
        if parent is None or not isinstance(info, dict):
            continue
        for group in ("dependencies", "optionalDependencies"):
            deps = info.get(group)
            if not isinstance(deps, dict):
                continue
            for dep_name, dep_value in deps.items():
                version = _clean_version(dep_value, major)
                child = keymap.get((dep_name, version)) if version else None
                if child:
                    b.add_edge(parent, child, None)

    importers = doc.get("importers")
    if isinstance(importers, dict):
        root = importers.get(".") or {}
        if len(importers) > 1:
            b.warn("pnpm workspace detected: only the root project was analyzed.")
    else:
        root = doc

    resolved_root: dict[str, str] = {}
    for group in ("dependencies", "devDependencies", "optionalDependencies"):
        section = root.get(group) if isinstance(root, dict) else None
        if not isinstance(section, dict):
            continue
        for dep_name, value in section.items():
            raw = value.get("version") if isinstance(value, dict) else value
            version = _clean_version(raw, major) if raw is not None else None
            if version:
                resolved_root.setdefault(dep_name, version)

    for d in declared:
        version = resolved_root.get(d.name)
        child = keymap.get((d.name, version)) if version else None
        if child:
            b.add_root(child, d.requested, d.scope)
        else:
            b.warn(f"Declared dependency '{d.name}' was not found in the lockfile.")
    if skipped:
        b.warn(f"{skipped} non-registry pnpm package(s) were skipped.")
    return b
