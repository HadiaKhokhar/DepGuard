import json

import pytest

from app.scanner import models
from app.scanner.models import ExtractionError, TooManyDependencies
from app.services.dependency_service import extract_dependencies

PKG = json.dumps({
    "name": "demo",
    "dependencies": {"a": "^1.0.0", "b": "^2.0.0"},
    "devDependencies": {"c": "^3.0.0"},
})

NPM_V3 = json.dumps({
    "lockfileVersion": 3,
    "packages": {
        "": {"name": "demo"},
        "node_modules/a": {"version": "1.0.0", "resolved": "https://r/a.tgz", "integrity": "sha512-a",
                           "dependencies": {"d": "^1.0.0"}},
        "node_modules/b": {"version": "2.0.0", "dependencies": {"d": "^2.0.0"}},
        "node_modules/b/node_modules/d": {"version": "2.0.0"},
        "node_modules/d": {"version": "1.0.0"},
        "node_modules/c": {"version": "3.0.0", "dev": True},
    },
})

NPM_V1 = json.dumps({
    "lockfileVersion": 1,
    "dependencies": {
        "a": {"version": "1.0.0", "requires": {"d": "^1.0.0"}},
        "d": {"version": "1.0.0"},
        "b": {"version": "2.0.0", "requires": {"d": "^2.0.0"},
              "dependencies": {"d": {"version": "2.0.0"}}},
        "c": {"version": "3.0.0", "dev": True},
    },
})

PNPM_V9 = """lockfileVersion: '9.0'
importers:
  .:
    dependencies:
      a:
        specifier: ^1.0.0
        version: 1.0.0
      b:
        specifier: ^2.0.0
        version: 2.0.0
    devDependencies:
      c:
        specifier: ^3.0.0
        version: 3.0.0
packages:
  a@1.0.0:
    resolution: {integrity: sha512-aaa}
  b@2.0.0:
    resolution: {integrity: sha512-bbb}
  c@3.0.0:
    resolution: {integrity: sha512-ccc}
  d@1.0.0:
    resolution: {integrity: sha512-d1}
  d@2.0.0:
    resolution: {integrity: sha512-d2}
snapshots:
  a@1.0.0:
    dependencies:
      d: 1.0.0
  b@2.0.0:
    dependencies:
      d: 2.0.0
  c@3.0.0: {}
  d@1.0.0: {}
  d@2.0.0: {}
"""

PNPM_V6 = """lockfileVersion: '6.0'
dependencies:
  a:
    specifier: ^1.0.0
    version: 1.0.0
  b:
    specifier: ^2.0.0
    version: 2.0.0
devDependencies:
  c:
    specifier: ^3.0.0
    version: 3.0.0
packages:
  /a@1.0.0:
    resolution: {integrity: sha512-aaa}
    dependencies:
      d: 1.0.0
    dev: false
  /b@2.0.0:
    resolution: {integrity: sha512-bbb}
    dependencies:
      d: 2.0.0
    dev: false
  /c@3.0.0:
    resolution: {integrity: sha512-ccc}
    dev: true
  /d@1.0.0:
    resolution: {integrity: sha512-d1}
    dev: false
  /d@2.0.0:
    resolution: {integrity: sha512-d2}
    dev: false
"""

YARN_CLASSIC = """# yarn lockfile v1


a@^1.0.0:
  version "1.0.0"
  resolved "https://registry.yarnpkg.com/a/-/a-1.0.0.tgz#abc"
  integrity sha512-aaa
  dependencies:
    d "^1.0.0"

b@^2.0.0:
  version "2.0.0"
  dependencies:
    d "^2.0.0"

c@^3.0.0:
  version "3.0.0"

d@^1.0.0:
  version "1.0.0"

d@^2.0.0:
  version "2.0.0"
"""

YARN_BERRY = """__metadata:
  version: 6
  cacheKey: 8

"a@npm:^1.0.0":
  version: 1.0.0
  resolution: "a@npm:1.0.0"
  dependencies:
    d: ^1.0.0
  checksum: aaa
  languageName: node
  linkType: hard

"b@npm:^2.0.0":
  version: 2.0.0
  resolution: "b@npm:2.0.0"
  dependencies:
    d: ^2.0.0
  languageName: node
  linkType: hard

"c@npm:^3.0.0":
  version: 3.0.0
  resolution: "c@npm:3.0.0"
  languageName: node
  linkType: hard

"d@npm:^1.0.0":
  version: 1.0.0
  resolution: "d@npm:1.0.0"
  languageName: node
  linkType: hard

"d@npm:^2.0.0":
  version: 2.0.0
  resolution: "d@npm:2.0.0"
  languageName: node
  linkType: hard

"demo@workspace:.":
  version: 0.0.0-use.local
  resolution: "demo@workspace:."
  dependencies:
    a: ^1.0.0
    b: ^2.0.0
  languageName: unknown
  linkType: soft
"""


@pytest.mark.parametrize("lockname,content", [
    ("package-lock.json", NPM_V3),
    ("package-lock.json", NPM_V1),
    ("pnpm-lock.yaml", PNPM_V9),
    ("pnpm-lock.yaml", PNPM_V6),
    ("yarn.lock", YARN_CLASSIC),
    ("yarn.lock", YARN_BERRY),
], ids=["npm-v3", "npm-v1", "pnpm-v9", "pnpm-v6", "yarn-classic", "yarn-berry"])
def test_same_project_in_every_format(lockname, content):
    result = extract_dependencies({"package.json": PKG, lockname: content})
    p = result.packages

    assert set(p) == {"a@1.0.0", "b@2.0.0", "c@3.0.0", "d@1.0.0", "d@2.0.0"}
    assert result.resolved_versions is True
    # root edges and nested resolution: each parent uses ITS OWN copy of d
    assert (None, "a@1.0.0") in result.edges
    assert ("a@1.0.0", "d@1.0.0") in result.edges
    assert ("b@2.0.0", "d@2.0.0") in result.edges
    assert ("a@1.0.0", "d@2.0.0") not in result.edges
    # direct vs transitive
    assert p["a@1.0.0"].is_direct and p["b@2.0.0"].is_direct and p["c@3.0.0"].is_direct
    assert not p["d@1.0.0"].is_direct and not p["d@2.0.0"].is_direct
    # scope
    assert p["c@3.0.0"].scope == "development"
    assert p["d@1.0.0"].scope == "production"
    assert p["a@1.0.0"].requested_version == "^1.0.0"


def test_integrity_and_source_are_captured():
    result = extract_dependencies({"package.json": PKG, "package-lock.json": NPM_V3})
    assert result.packages["a@1.0.0"].integrity == "sha512-a"
    assert result.packages["a@1.0.0"].source == "https://r/a.tgz"
    pnpm = extract_dependencies({"package.json": PKG, "pnpm-lock.yaml": PNPM_V9})
    assert pnpm.packages["a@1.0.0"].integrity == "sha512-aaa"


def test_deduplication_keeps_every_relationship():
    lock = json.dumps({"lockfileVersion": 3, "packages": {
        "": {},
        "node_modules/a": {"version": "1.0.0", "dependencies": {"d": "^2.0.0"}},
        "node_modules/b": {"version": "1.0.0", "dependencies": {"d": "^2.0.0"}},
        "node_modules/a/node_modules/d": {"version": "2.0.0"},
        "node_modules/b/node_modules/d": {"version": "2.0.0"},
    }})
    pkg = json.dumps({"dependencies": {"a": "1", "b": "1"}})
    result = extract_dependencies({"package.json": pkg, "package-lock.json": lock})
    assert len(result.packages) == 3                       # d@2.0.0 stored once
    assert ("a@1.0.0", "d@2.0.0") in result.edges          # both parents kept
    assert ("b@1.0.0", "d@2.0.0") in result.edges


def test_scoped_package_names():
    lock = json.dumps({"lockfileVersion": 3, "packages": {
        "": {}, "node_modules/@babel/core": {"version": "7.0.0"},
    }})
    pkg = json.dumps({"dependencies": {"@babel/core": "^7.0.0"}})
    result = extract_dependencies({"package.json": pkg, "package-lock.json": lock})
    assert "@babel/core@7.0.0" in result.packages


def test_cycle_does_not_hang():
    lock = json.dumps({"lockfileVersion": 3, "packages": {
        "": {},
        "node_modules/a": {"version": "1.0.0", "dependencies": {"d": "1"}},
        "node_modules/d": {"version": "1.0.0", "dependencies": {"a": "1"}},
    }})
    pkg = json.dumps({"dependencies": {"a": "1"}})
    result = extract_dependencies({"package.json": pkg, "package-lock.json": lock})
    assert len(result.packages) == 2


def test_missing_lockfile_states_the_limitation():
    result = extract_dependencies({"package.json": PKG})
    assert result.resolved_versions is False
    assert any("lockfile" in w.lower() for w in result.warnings)
    assert all(r.version is None for r in result.packages.values())
    assert all(r.is_direct for r in result.packages.values())


def test_production_wins_when_listed_in_both_groups():
    pkg = json.dumps({"dependencies": {"x": "1"}, "devDependencies": {"x": "1"}})
    result = extract_dependencies({"package.json": pkg})
    assert result.packages["x@unresolved"].scope == "production"


def test_unused_second_lockfile_is_reported():
    result = extract_dependencies(
        {"package.json": PKG, "package-lock.json": NPM_V3, "yarn.lock": YARN_CLASSIC}
    )
    assert any("only package-lock.json was used" in w for w in result.warnings)


def test_missing_package_json():
    with pytest.raises(ExtractionError):
        extract_dependencies({"package-lock.json": NPM_V3})


@pytest.mark.parametrize("files", [
    {"package.json": "{not json"},
    {"package.json": "[]"},
    {"package.json": PKG, "package-lock.json": "{not json"},
    {"package.json": PKG, "package-lock.json": "{}"},
    {"package.json": PKG, "pnpm-lock.yaml": "lockfileVersion: [unclosed"},
    {"package.json": PKG, "pnpm-lock.yaml": "- just\n- a list\n"},
    {"package.json": PKG, "yarn.lock": '  version "1"\n'},
])
def test_malformed_input_raises_clean_error(files):
    with pytest.raises(ExtractionError):
        extract_dependencies(files)


def test_dependency_limit(monkeypatch):
    monkeypatch.setattr(models, "MAX_PACKAGES", 2)
    with pytest.raises(TooManyDependencies):
        extract_dependencies({"package.json": PKG, "package-lock.json": NPM_V3})
