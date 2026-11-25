"""Hash-map package index (built on Python's dict, as the project spec allows).

A dict hashes the key to a bucket, so lookup/insert/delete are O(1) on AVERAGE.
Worst case is O(n) if many keys collide into one bucket, which Python makes very
unlikely with its randomized string hashing.

Two indexes are kept:
  by key   "lodash@4.17.21" -> record     (deduplication: one record per name@version)
  by name  "lodash"         -> [keys...]  (find every installed version of a package)
"""
from __future__ import annotations


class PackageIndex:
    def __init__(self) -> None:
        self._by_key: dict[str, object] = {}
        self._by_name: dict[str, list[str]] = {}

    def add(self, key: str, name: str, record: object = None) -> bool:
        """Stores a package. Returns False (and stores nothing) if the key already exists."""
        if key in self._by_key:
            return False
        self._by_key[key] = record
        self._by_name.setdefault(name.strip().lower(), []).append(key)
        return True

    def get(self, key: str, default=None):
        return self._by_key.get(key, default)

    def keys_for_name(self, name: str) -> list[str]:
        return list(self._by_name.get(name.strip().lower(), []))

    def __contains__(self, key: str) -> bool:
        return key in self._by_key

    def __len__(self) -> int:
        return len(self._by_key)

    def keys(self) -> list[str]:
        return list(self._by_key)
