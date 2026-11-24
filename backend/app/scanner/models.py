"""Standard dependency model shared by every parser and every later module.

GraphBuilder is the key class:
  - packages: a dict (hash map) keyed by "name@version", so a package that
    appears under many parents is stored ONCE (deduplication, O(1) average).
  - edges: a dict keyed by (parent_key, child_key), so every separate
    relationship is preserved. parent_key None means "the project root".
"""
from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass, field

MAX_PACKAGES = 10_000
PRODUCTION = "production"
DEVELOPMENT = "development"
MAX_WARNINGS = 25


class ExtractionError(Exception):
    """A manifest or lockfile could not be read. The message is safe to show."""


class TooManyDependencies(ExtractionError):
    pass


def normalize_name(name: str) -> str:
    return name.strip().lower()


def make_key(name: str, version: str | None) -> str:
    return f"{normalize_name(name)}@{version or 'unresolved'}"


@dataclass
class DeclaredDependency:
    """One entry from package.json."""
    name: str
    requested: str
    scope: str


@dataclass
class PackageRecord:
    name: str
    version: str | None
    source: str | None = None
    integrity: str | None = None
    license: str | None = None
    is_direct: bool = False
    requested_version: str | None = None
    scope: str = PRODUCTION

    @property
    def key(self) -> str:
        return make_key(self.name, self.version)


@dataclass
class ExtractionResult:
    project_name: str | None
    lockfile: str | None
    resolved_versions: bool
    packages: dict[str, PackageRecord]
    edges: dict[tuple[str | None, str], str | None]
    warnings: list[str]


class GraphBuilder:
    def __init__(self) -> None:
        self.packages: dict[str, PackageRecord] = {}
        self.edges: dict[tuple[str | None, str], str | None] = {}
        self.roots: dict[str, tuple[str | None, str]] = {}  # key -> (requested, scope)
        self.warnings: list[str] = []

    def warn(self, message: str) -> None:
        if len(self.warnings) < MAX_WARNINGS:
            self.warnings.append(message)

    def add_package(
        self,
        name: str,
        version: str | None,
        source: str | None = None,
        integrity: str | None = None,
        license: str | None = None,
    ) -> str:
        key = make_key(name, version)
        record = self.packages.get(key)
        if record is None:
            if len(self.packages) >= MAX_PACKAGES:
                raise TooManyDependencies(
                    f"The project has more than {MAX_PACKAGES} packages, which is over the scan limit."
                )
            self.packages[key] = PackageRecord(
                name=name, version=version, source=source, integrity=integrity, license=license
            )
        else:  # same package seen again: keep one record, fill any missing metadata
            record.source = record.source or source
            record.integrity = record.integrity or integrity
            record.license = record.license or license
        return key

    def add_edge(self, parent: str | None, child: str, requested: str | None = None) -> None:
        self.edges.setdefault((parent, child), requested)

    def add_root(self, child: str, requested: str | None, scope: str) -> None:
        """The project root depends directly on `child`."""
        self.add_edge(None, child, requested)
        previous = self.roots.get(child)
        if previous is None or (previous[1] == DEVELOPMENT and scope == PRODUCTION):
            self.roots[child] = (requested, scope)

    def finalize(self) -> None:
        """Marks direct packages and assigns production/development scope.

        BFS from the production roots: everything reachable is 'production',
        everything else is 'development'.
        """
        adjacency: dict[str, list[str]] = defaultdict(list)
        for parent, child in self.edges:
            if parent is not None:
                adjacency[parent].append(child)

        seen = {k for k, (_, scope) in self.roots.items() if scope == PRODUCTION}
        queue = deque(seen)
        while queue:
            node = queue.popleft()
            for child in adjacency[node]:
                if child not in seen:
                    seen.add(child)
                    queue.append(child)

        for key, record in self.packages.items():
            record.scope = PRODUCTION if key in seen else DEVELOPMENT
            if key in self.roots:
                record.is_direct = True
                record.requested_version = self.roots[key][0]
