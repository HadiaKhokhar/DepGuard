"""Merge sort (divide and conquer), written by hand.

  1. SPLIT the list in half until each piece has 0 or 1 items (already sorted).
  2. MERGE two sorted halves by repeatedly taking the smaller front item.

There are log2(n) levels and each level does O(n) merging work: O(n log n) time
in every case. It needs O(n) extra memory for the merged lists. It is STABLE:
equal keys keep their original order (we take from the left half on ties).

reverse=True sorts descending and stays stable.
"""
from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any

from app.algorithms.trace import StepRecorder


@dataclass
class SortResult:
    items: list
    comparisons: int
    steps: list[dict]
    truncated: bool


def merge_sort_traced(
    items: Iterable,
    key: Callable[[Any], Any] | None = None,
    reverse: bool = False,
    recorder: StepRecorder | None = None,
) -> SortResult:
    keyf = key if key is not None else (lambda x: x)
    rec = recorder if recorder is not None else StepRecorder(0)
    comparisons = 0

    def show(seq):
        return [keyf(x) for x in seq]

    def merge(left: list, right: list) -> list:
        nonlocal comparisons
        out: list = []
        i = j = 0
        while i < len(left) and j < len(right):
            comparisons += 1
            a, b = keyf(left[i]), keyf(right[j])
            take_left = a >= b if reverse else a <= b   # ties take LEFT => stable
            if take_left:
                out.append(left[i])
                i += 1
            else:
                out.append(right[j])
                j += 1
        out.extend(left[i:])
        out.extend(right[j:])
        return out

    def sort(seq: list, depth: int) -> list:
        if len(seq) <= 1:
            return seq
        mid = len(seq) // 2
        if rec.recording:
            rec.add(op="split", depth=depth, values=show(seq),
                    left=show(seq[:mid]), right=show(seq[mid:]))
        left = sort(seq[:mid], depth + 1)
        right = sort(seq[mid:], depth + 1)
        merged = merge(left, right)
        if rec.recording:
            rec.add(op="merge", depth=depth, left=show(left), right=show(right), result=show(merged))
        return merged

    result = sort(list(items), 0)
    return SortResult(result, comparisons, rec.steps, rec.truncated)


def merge_sort(items: Iterable, key: Callable[[Any], Any] | None = None, reverse: bool = False) -> list:
    """Convenience wrapper: returns just the sorted list."""
    return merge_sort_traced(items, key=key, reverse=reverse).items
