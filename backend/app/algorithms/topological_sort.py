"""Topological sort with Kahn's algorithm.

Idea: a node with in-degree 0 has nobody that must come before it, so it can be
output now. Output it, "remove" its outgoing edges (decrease each child's in-degree),
and any child that reaches 0 joins the queue.

If the graph has a cycle, the nodes on the cycle never reach in-degree 0, so fewer
than V nodes are output. That is how Kahn's algorithm detects cycles.

Edge A -> B means "A depends on B", so parents come out BEFORE children.
Reverse the list to get an install order (dependencies first).

Time O(V + E), Space O(V).
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from itertools import islice

from app.algorithms.graph import DirectedGraph
from app.algorithms.trace import PREVIEW_SIZE, StepRecorder


@dataclass
class TopoResult:
    order: list[str]
    has_cycle: bool
    remaining: list[str]               # nodes never output (on a cycle, or only reachable through one)
    initial_indegrees: dict[str, int]
    operations: int
    steps: list[dict]
    truncated: bool


def topological_sort(graph: DirectedGraph, recorder: StepRecorder | None = None) -> TopoResult:
    rec = recorder if recorder is not None else StepRecorder()
    indegree = graph.in_degrees()
    initial = dict(indegree)
    queue = deque(n for n in graph.nodes() if indegree[n] == 0)
    order: list[str] = []
    operations = 0

    if rec.recording:
        rec.add(op="init", queue=list(islice(queue, PREVIEW_SIZE)), queue_size=len(queue), output_count=0)

    while queue:
        node = queue.popleft()
        operations += 1
        order.append(node)
        if rec.recording:
            rec.add(op="output", node=node, queue=list(islice(queue, PREVIEW_SIZE)),
                    queue_size=len(queue), output_count=len(order))
        for child in graph.neighbors(node):
            operations += 1
            indegree[child] -= 1
            if rec.recording:
                rec.add(op="decrement", node=child, source=node, indegree=indegree[child],
                        queue_size=len(queue), output_count=len(order))
            if indegree[child] == 0:
                queue.append(child)
                if rec.recording:
                    rec.add(op="enqueue", node=child, queue=list(islice(queue, PREVIEW_SIZE)),
                            queue_size=len(queue), output_count=len(order))

    has_cycle = len(order) < graph.node_count
    done = set(order)
    remaining = [n for n in graph.nodes() if n not in done] if has_cycle else []
    return TopoResult(order, has_cycle, remaining, initial, operations, rec.steps, rec.truncated)
