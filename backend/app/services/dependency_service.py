"""Turns the downloaded files into one standard ExtractionResult."""
from app.scanner.models import ExtractionError, ExtractionResult, GraphBuilder, PackageRecord
from app.scanner.npm_lock import parse_npm_lock
from app.scanner.package_json import parse_package_json
from app.scanner.pnpm_lock import parse_pnpm_lock
from app.scanner.yarn_lock import parse_yarn_lock

# First match wins.
LOCKFILE_PRIORITY = (
    ("package-lock.json", parse_npm_lock),
    ("npm-shrinkwrap.json", parse_npm_lock),
    ("pnpm-lock.yaml", parse_pnpm_lock),
    ("yarn.lock", parse_yarn_lock),
)


def extract_dependencies(files: dict[str, str]) -> ExtractionResult:
    if "package.json" not in files:
        raise ExtractionError("No package.json was found at the repository root.")

    manifest = parse_package_json(files["package.json"])
    warnings = list(manifest.warnings)

    lock_name, parser = next(
        ((n, p) for n, p in LOCKFILE_PRIORITY if n in files), (None, None)
    )

    if parser is None:
        # Without a lockfile we only know the declared RANGES, never exact versions.
        builder = GraphBuilder()
        for d in manifest.declared:
            builder.add_root(builder.add_package(d.name, None), d.requested, d.scope)
        warnings.append(
            "No supported lockfile was found. Exact resolved versions cannot be established, "
            "so transitive dependencies are unknown and vulnerability matching is not possible."
        )
        resolved = False
    else:
        builder = parser(files[lock_name], manifest.declared)
        warnings.extend(builder.warnings)
        others = [n for n, _ in LOCKFILE_PRIORITY if n in files and n != lock_name]
        if others:
            warnings.append(f"Also found {', '.join(others)}; only {lock_name} was used.")
        resolved = True

    builder.finalize()
    return ExtractionResult(
        project_name=manifest.name,
        lockfile=lock_name,
        resolved_versions=resolved,
        packages=builder.packages,
        edges=builder.edges,
        warnings=warnings,
    )
