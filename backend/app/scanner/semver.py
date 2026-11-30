"""Minimal npm-style semantic version parsing and comparison.

version_key("1.2.3-beta.1") returns a tuple that sorts correctly with normal
Python comparison, so  key_a < key_b  means "version a is older than b".
  - 1.9.0 < 1.10.0   (numbers compare as numbers, not text)
  - 1.0.0-beta < 1.0.0  (a pre-release is older than its release)
Returns None for text that is not a version (git URLs, ranges, ...).
"""
import re

_RE = re.compile(
    r"^[v=]*(\d+)(?:\.(\d+))?(?:\.(\d+))?(?:-([0-9A-Za-z.-]+))?(?:\+[0-9A-Za-z.-]+)?$"
)


def version_key(text) -> tuple | None:
    if not isinstance(text, str):
        return None
    match = _RE.match(text.strip())
    if not match:
        return None
    major, minor, patch = (int(match.group(i) or 0) for i in (1, 2, 3))
    pre = match.group(4)
    if pre is None:
        tail: tuple = (1,)                      # a release sorts AFTER any pre-release
    else:
        ids = [(0, int(p), "") if p.isdigit() else (1, 0, p) for p in pre.split(".")]
        tail = (0, *ids)
    return (major, minor, patch, tail)


def compare_versions(a, b) -> int | None:
    """-1 if a < b, 0 if equal, 1 if a > b, None if either is not a version."""
    ka, kb = version_key(a), version_key(b)
    if ka is None or kb is None:
        return None
    return (ka > kb) - (ka < kb)


def major_of(text) -> int | None:
    key = version_key(text)
    return key[0] if key else None
