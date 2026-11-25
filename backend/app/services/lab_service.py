"""Algorithm Lab reports for the heap, merge sort and binary search.

All three use REAL packages from the scan, taken in BFS order from the root.
"""
from app.algorithms.baselines import linear_search
from app.algorithms.bfs import bfs
from app.algorithms.binary_search import binary_search
from app.algorithms.merge_sort import merge_sort, merge_sort_traced
from app.algorithms.priority_queue import MinHeap
from app.algorithms.trace import StepRecorder
from app.services.graph_service import ROOT_ID, ScanGraph


def _sample(sg: ScanGraph, count: int) -> tuple[list[str], dict[str, int]]:
    result = bfs(sg.graph, ROOT_ID, StepRecorder(0))
    keys = [k for k in result.order if k != ROOT_ID][:count]
    return keys, result.distance


def heap_lab(sg: ScanGraph, count: int) -> dict:
    keys, depth = _sample(sg, count)
    fan_in = sg.graph.in_degrees()
    heap = MinHeap()
    steps: list[dict] = []

    for key in keys:
        priority = (-fan_in[key], depth[key], key)   # most dependents first, then shallowest
        heap.push(priority, key)
        steps.append({"op": "insert", "item": key, "priority": list(priority),
                      "heap": heap.snapshot(), "comparisons": heap.comparisons, "swaps": heap.swaps})

    extraction_order: list[str] = []
    while not heap.is_empty():
        next_priority, next_item = heap.peek()
        heap.pop()
        extraction_order.append(next_item)
        steps.append({"op": "extract", "item": next_item, "priority": list(next_priority),
                      "heap": heap.snapshot(), "comparisons": heap.comparisons, "swaps": heap.swaps})

    return {
        "algorithm": "priority_queue",
        "description": "Priority = (-dependents, depth, name). Phase 4 replaces this with (severity, -risk) for findings.",
        "item_count": len(keys),
        "extraction_order": extraction_order,
        "comparisons": heap.comparisons,
        "swaps": heap.swaps,
        "steps": steps,
        "complexity": {"insert": "O(log n)", "extract": "O(log n)", "peek": "O(1)", "space": "O(n)"},
    }


def merge_sort_lab(sg: ScanGraph, count: int, reverse: bool) -> dict:
    keys, _ = _sample(sg, count)
    result = merge_sort_traced(keys, reverse=reverse, recorder=StepRecorder())
    return {
        "algorithm": "merge_sort",
        "original": keys,
        "sorted": result.items,
        "reverse": reverse,
        "comparisons": result.comparisons,
        "steps": result.steps,
        "steps_truncated": result.truncated,
        "complexity": {"time": "O(n log n)", "space": "O(n)", "n": len(keys)},
    }


def binary_search_lab(sg: ScanGraph, target: str | None) -> dict:
    packages = [k for k in sg.graph.nodes() if k != ROOT_ID]
    index = merge_sort(packages)                    # sorted by OUR merge sort: precondition guaranteed
    if not index:
        return {"algorithm": "binary_search", "index_size": 0, "found": False, "steps": [],
                "note": "This scan has no packages to search."}

    wanted = target.strip().lower() if target and target.strip() else index[len(index) // 3]
    result = binary_search(index, wanted, recorder=StepRecorder())
    _, linear_comparisons = linear_search(index, wanted)
    return {
        "algorithm": "binary_search",
        "target": wanted,
        "found": result.found,
        "index": result.index,
        "index_size": len(index),
        "comparisons": result.comparisons,
        "linear_search_comparisons": linear_comparisons,
        "sorted_index_preview": index[:25],
        "steps": result.steps,
        "complexity": {"time": "O(log n)", "space": "O(1)", "n": len(index)},
    }
