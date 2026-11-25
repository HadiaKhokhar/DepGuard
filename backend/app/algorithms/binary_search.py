"""Binary search on a SORTED list.

Look at the middle item. If it equals the target, done. If the target is bigger,
the answer can only be in the right half; otherwise the left half. Each probe
halves the search range, so at most floor(log2 n) + 1 probes are needed.

Time O(log n), Space O(1). Each probe is counted as one comparison (a three-way
comparison: equal / smaller / bigger).

PRECONDITION: the list must be sorted. Checking that costs O(n), which would defeat
the point, so verify=False by default. DepGuard builds its index with merge_sort,
which guarantees the order. Pass verify=True when the source of the list is unknown.
"""
from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

from app.algorithms.trace import StepRecorder


@dataclass
class SearchResult:
    index: int            # -1 when not found
    found: bool
    comparisons: int
    steps: list[dict]
    truncated: bool


def is_sorted(items: Sequence, key: Callable[[Any], Any] | None = None) -> bool:
    keyf = key if key is not None else (lambda x: x)
    return all(keyf(items[i]) <= keyf(items[i + 1]) for i in range(len(items) - 1))


def binary_search(
    items: Sequence,
    target: Any,
    key: Callable[[Any], Any] | None = None,
    recorder: StepRecorder | None = None,
    verify: bool = False,
) -> SearchResult:
    if verify and not is_sorted(items, key):
        raise ValueError("binary_search requires a sorted collection")
    keyf = key if key is not None else (lambda x: x)
    rec = recorder if recorder is not None else StepRecorder()

    low, high = 0, len(items) - 1
    comparisons = 0
    while low <= high:
        mid = (low + high) // 2
        value = keyf(items[mid])
        comparisons += 1
        if value == target:
            if rec.recording:
                rec.add(op="probe", low=low, mid=mid, high=high, value=value, target=target, result="found")
            return SearchResult(mid, True, comparisons, rec.steps, rec.truncated)
        direction = "go_right" if value < target else "go_left"
        if rec.recording:
            rec.add(op="probe", low=low, mid=mid, high=high, value=value, target=target, result=direction)
        if value < target:
            low = mid + 1
        else:
            high = mid - 1
    if rec.recording:
        rec.add(op="not_found", low=low, high=high, target=target)
    return SearchResult(-1, False, comparisons, rec.steps, rec.truncated)
