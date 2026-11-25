"""Breadth-First Search with a queue.

BFS visits nodes level by level: first everything 1 edge from the start, then
everything 2 edges away, and so on. Because the FIRST time BFS reaches a node is
along a path with the fewest edges, the stored `parent` links give the SHORTEST
dependency path from the project root to any package.

Example (PROJECT -> A, B ; A -> C, D ; D -> F ; B -> E):
    order    = [PROJECT, A, B, C, D, E, F]
    path to F = [PROJECT, A, D, F]

Time  O(V + E): each node is dequeued once, each edge examined once.
Space O(V): the queue, the parent map and the distance map.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from itertools import islice

from app.algorithms.graph import DirectedGraph
from app.algorithms.trace import PREVIEW_SIZE, StepRecorder


@dataclass
class BFSResult:
    order: list[str]                 # order in which nodes were dequeued (visited)
    parent: dict[str, str | None]    # who discovered each node
    distance: dict[str, int]         # number of edges from the start
    operations: int                  # dequeues + edge examinations
    steps: list[dict]
    truncated: bool

    @property
    def visited_count(self) -> int:
        return len(self.order)

    def path_to(self, target: str) -> list[str] | None:
        """Walks parent links backwards from target to start. None if unreachable."""
        if target not in self.parent:
            return None
        path = []
        current: str | None = target
        while current is not None:
            path.append(current)
            current = self.parent[current]
        path.reverse()
        return path


def bfs(graph: DirectedGraph, start: str, recorder: StepRecorder | None = None) -> BFSResult:
    if not graph.has_node(start):
        raise KeyError(f"Start node is not in the graph: {start}")
    rec = recorder if recorder is not None else StepRecorder()

    parent: dict[str, str | None] = {start: None}   # doubles as the "visited" set
    distance = {start: 0}
    order: list[str] = []
    queue = deque([start])
    operations = 0

    if rec.recording:
        rec.add(op="start", node=start, queue=[start], queue_size=1, visited_count=1)

    while queue:
        node = queue.popleft()
        operations += 1
        order.append(node)
        if rec.recording:
            rec.add(op="dequeue", node=node, queue=list(islice(queue, PREVIEW_SIZE)),
                    queue_size=len(queue), visited_count=len(parent))
        for child in graph.neighbors(node):
            operations += 1
            if child in parent:
                if rec.recording:
                    rec.add(op="skip", node=child, source=node, visited_count=len(parent))
                continue
            parent[child] = node
            distance[child] = distance[node] + 1
            queue.append(child)
            if rec.recording:
                rec.add(op="discover", node=child, source=node, queue=list(islice(queue, PREVIEW_SIZE)),
                        queue_size=len(queue), visited_count=len(parent))

    return BFSResult(order, parent, distance, operations, rec.steps, rec.truncated)
