"""Parser for package.json: declared dependencies and requested version ranges.

Note: package.json holds RANGES (like ^4.17.0), not installed versions.
Exact versions only come from a lockfile.
"""
import json
from dataclasses import dataclass

from app.scanner.models import DEVELOPMENT, PRODUCTION, DeclaredDependency, ExtractionError

GROUPS = (
    ("dependencies", PRODUCTION),
    ("optionalDependencies", PRODUCTION),
    ("devDependencies", DEVELOPMENT),
)


@dataclass
class PackageManifest:
    name: str | None
    declared: list[DeclaredDependency]
    warnings: list[str]


def parse_package_json(text: str) -> PackageManifest:
    try:
        data = json.loads(text)
    except (ValueError, RecursionError) as exc:
        raise ExtractionError("package.json is not valid JSON.") from exc
    if not isinstance(data, dict):
        raise ExtractionError("package.json must contain a JSON object.")

    warnings: list[str] = []
    declared: dict[str, DeclaredDependency] = {}
    for group, scope in GROUPS:
        section = data.get(group)
        if section is None:
            continue
        if not isinstance(section, dict):
            warnings.append(f"'{group}' is not an object and was ignored.")
            continue
        for name, requested in section.items():
            if not isinstance(requested, str) or not name or len(name) > 214:
                warnings.append(f"Ignored a malformed entry in '{group}'.")
                continue
            existing = declared.get(name)
            # A package listed as both production and dev counts as production.
            if existing is None or (existing.scope == DEVELOPMENT and scope == PRODUCTION):
                declared[name] = DeclaredDependency(name, requested, scope)

    if "workspaces" in data:
        warnings.append("Workspaces detected: only the root package.json was analyzed.")
    project_name = data.get("name") if isinstance(data.get("name"), str) else None
    return PackageManifest(project_name, list(declared.values()), warnings)
