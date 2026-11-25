"""Simple O(n^2) / O(n) algorithms used ONLY as comparison baselines in the
performance experiments (insertion sort vs merge sort, linear vs binary search)."""
from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any


def insertion_sort(items: Sequence, key: Callable[[Any], Any] | None = None) -> tuple[list, int]:
    """Returns (sorted list, comparisons). O(n^2) worst case, O(n) if already sorted."""
    keyf = key if key is not None else (lambda x: x)
    data = list(items)
    comparisons = 0
    for i in range(1, len(data)):
        current = data[i]
        j = i - 1
        while j >= 0:
            comparisons += 1
            if keyf(data[j]) > keyf(current):
                data[j + 1] = data[j]
                j -= 1
            else:
                break
        data[j + 1] = current
    return data, comparisons


def linear_search(items: Sequence, target: Any, key: Callable[[Any], Any] | None = None) -> tuple[int, int]:
    """Returns (index or -1, comparisons). O(n)."""
    keyf = key if key is not None else (lambda x: x)
    for i, item in enumerate(items):
        if keyf(item) == target:
            return i, i + 1
    return -1, len(items)
