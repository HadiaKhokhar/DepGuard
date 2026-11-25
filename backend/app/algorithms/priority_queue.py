"""Binary MIN-heap (written by hand; heapq is deliberately NOT used).

A heap is a complete binary tree stored in a plain list:
    parent of i   = (i - 1) // 2
    children of i = 2i + 1 and 2i + 2
Heap rule: every parent is <= its children, so the smallest item is always at index 0.

  push: append at the end, then SIFT UP (swap with parent while smaller). O(log n)
  pop : take index 0, move the last item to the root, then SIFT DOWN. O(log n)
  peek: look at index 0. O(1)

Ties are broken by insertion order (a counter), so equal priorities come out FIFO.

Priority for findings: (severity rank, -risk score). Smaller tuple = more urgent,
so Critical beats High, and within one severity a higher risk score comes first.
"""
from __future__ import annotations

SEVERITY_RANK = {"critical": 0, "high": 1, "medium": 2, "low": 3}
UNKNOWN_RANK = 4


def finding_priority(severity: str, risk_score: float) -> tuple[int, float]:
    return (SEVERITY_RANK.get(str(severity).lower(), UNKNOWN_RANK), -float(risk_score))


class MinHeap:
    def __init__(self) -> None:
        self._data: list[tuple] = []   # entries are (priority, insertion_counter, item)
        self._counter = 0
        self.comparisons = 0
        self.swaps = 0

    def __len__(self) -> int:
        return len(self._data)

    def is_empty(self) -> bool:
        return not self._data

    def _less(self, i: int, j: int) -> bool:
        self.comparisons += 1
        a, b = self._data[i], self._data[j]
        return (a[0], a[1]) < (b[0], b[1])

    def _swap(self, i: int, j: int) -> None:
        self.swaps += 1
        self._data[i], self._data[j] = self._data[j], self._data[i]

    def _sift_up(self, i: int) -> None:
        while i > 0:
            parent = (i - 1) // 2
            if self._less(i, parent):
                self._swap(i, parent)
                i = parent
            else:
                break

    def _sift_down(self, i: int) -> None:
        n = len(self._data)
        while True:
            left, right, smallest = 2 * i + 1, 2 * i + 2, i
            if left < n and self._less(left, smallest):
                smallest = left
            if right < n and self._less(right, smallest):
                smallest = right
            if smallest == i:
                break
            self._swap(i, smallest)
            i = smallest

    def push(self, priority, item) -> None:
        self._data.append((priority, self._counter, item))
        self._counter += 1
        self._sift_up(len(self._data) - 1)

    def peek(self) -> tuple:
        if not self._data:
            raise IndexError("peek from an empty heap")
        return self._data[0][0], self._data[0][2]

    def pop(self) -> tuple:
        if not self._data:
            raise IndexError("pop from an empty heap")
        top = self._data[0]
        last = self._data.pop()
        if self._data:
            self._data[0] = last
            self._sift_down(0)
        return top[0], top[2]

    def snapshot(self) -> list[dict]:
        """The heap array in order (index i has children 2i+1 and 2i+2). Used by the Lab."""
        return [
            {"item": item, "priority": list(p) if isinstance(p, tuple) else p}
            for p, _, item in self._data
        ]
