"""Parser for package-lock.json / npm-shrinkwrap.json (lockfile v1, v2 and v3).

v2/v3 use a flat "packages" map whose keys are install paths, for example:
    node_modules/a
    node_modules/b/node_modules/d      <- a nested copy of d, used only by b
To find which copy a package uses, Node walks UP the path. _resolve() does the same.
"""
import json

from app.scanner.models import DeclaredDependency, ExtractionError, GraphBuilder


def _str(value) -> str | None:
    return value if isinstance(value, str) else None


def parse_npm_lock(text: str, declared: list[DeclaredDependency]) -> GraphBuilder:
    try:
        lock = json.loads(text)
    except (ValueError, RecursionError) as exc:
        raise ExtractionError("The npm lockfile is not valid JSON.") from exc
    if not isinstance(lock, dict):
        raise ExtractionError("The npm lockfile must contain a JSON object.")

    builder = GraphBuilder()
    try:
        if isinstance(lock.get("packages"), dict):
            _parse_modern(lock["packages"], declared, builder)
        elif isinstance(lock.get("dependencies"), dict):
            _parse_v1(lock["dependencies"], declared, builder)
        else:
            raise ExtractionError("Unrecognized package-lock.json structure.")
    except RecursionError as exc:
        raise ExtractionError("The npm lockfile is nested too deeply to analyze.") from exc
    return builder


def _resolve(path_to_key: dict[str, str], base: str, name: str) -> str | None:
    """Find which installed copy of `name` is visible from the package at `base`."""
    while True:
        candidate = f"{base}/node_modules/{name}" if base else f"node_modules/{name}"
        if candidate in path_to_key:
            return path_to_key[candidate]
        if not base:
            return None
        pos = base.rfind("/node_modules/")
        base = base[:pos] if pos != -1 else ""


def _parse_modern(packages: dict, declared: list[DeclaredDependency], b: GraphBuilder) -> None:
    marker = "node_modules/"
    path_to_key: dict[str, str] = {}
    workspace_entries = 0

    # Pass 1: one record per unique name@version (the dict deduplicates).
    for path, entry in packages.items():
        if path == "" or not isinstance(entry, dict) or entry.get("link"):
            continue
        pos = path.rfind(marker)
        if pos == -1:
            workspace_entries += 1
            continue
        name = _str(entry.get("name")) or path[pos + len(marker):]
        version = _str(entry.get("version"))
        if not version:
            continue
        path_to_key[path] = b.add_package(
            name,
            version,
            source=_str(entry.get("resolved")),
            integrity=_str(entry.get("integrity")),
            license=_str(entry.get("license")),
        )

    # Pass 2: edges. Every path keeps its own relationships.
    unresolved = 0
    for path, key in path_to_key.items():
        entry = packages[path]
        for group, required in (
            ("dependencies", True),
            ("optionalDependencies", False),
            ("peerDependencies", False),
        ):
            deps = entry.get(group)
            if not isinstance(deps, dict):
                continue
            for dep_name, dep_range in deps.items():
                child = _resolve(path_to_key, path, dep_name)
                if child:
                    b.add_edge(key, child, _str(dep_range))
                elif required:
                    unresolved += 1

    for d in declared:
        child = _resolve(path_to_key, "", d.name)
        if child:
            b.add_root(child, d.requested, d.scope)
        else:
            b.warn(f"Declared dependency '{d.name}' was not found in the lockfile.")

    if workspace_entries:
        b.warn(f"{workspace_entries} workspace package(s) in the lockfile were not analyzed.")
    if unresolved:
        b.warn(f"{unresolved} dependency reference(s) could not be matched to an installed package.")


def _parse_v1(top: dict, declared: list[DeclaredDependency], b: GraphBuilder) -> None:
    key_by_node: dict[int, str] = {}

    def register(name: str, node: dict) -> None:
        version = _str(node.get("version"))
        if version:
            key_by_node[id(node)] = b.add_package(
                name, version, source=_str(node.get("resolved")), integrity=_str(node.get("integrity"))
            )
        nested = node.get("dependencies")
        if isinstance(nested, dict):
            for child_name, child in nested.items():
                if isinstance(child, dict):
                    register(child_name, child)

    for name, node in top.items():
        if isinstance(node, dict):
            register(name, node)

    def link(level: dict, chain: list[dict]) -> None:
        for node in level.values():
            parent = key_by_node.get(id(node)) if isinstance(node, dict) else None
            if parent is None:
                continue
            own = node.get("dependencies") if isinstance(node.get("dependencies"), dict) else {}
            scopes = [own] + list(reversed(chain))  # nearest copy wins, like Node
            requires = node.get("requires")
            for req_name, req_range in (requires.items() if isinstance(requires, dict) else []):
                for scope in scopes:
                    child = scope.get(req_name)
                    if isinstance(child, dict) and id(child) in key_by_node:
                        b.add_edge(parent, key_by_node[id(child)], _str(req_range))
                        break
            if own:
                link(own, chain + [own])

    link(top, [top])

    for d in declared:
        node = top.get(d.name)
        if isinstance(node, dict) and id(node) in key_by_node:
            b.add_root(key_by_node[id(node)], d.requested, d.scope)
        else:
            b.warn(f"Declared dependency '{d.name}' was not found in the lockfile.")
